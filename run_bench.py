"""Run a physical LED -> LDR experiment and save measurements and verdicts."""
import argparse
import csv
import json
import statistics
import time
from datetime import datetime, timezone
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import serial

class Bench:
    def __init__(self, board):
        self.board = board

    def ask(self, command):
        self.board.write((command+'\n').encode('ascii'))
        raw = self.board.readline(100)
        if not raw.endswith(b'\n'):
            raise TimeoutError(f'No complete reply to {command!r}; check firmware/USB')
        return raw.decode('ascii').strip()

    def expect(self, command, expected):
        actual = self.ask(command)
        if actual != expected:
            raise RuntimeError(f'{command!r}: expected {expected!r}, got {actual!r}')

    def read(self):
        reply = self.ask('READ')
        if not reply.startswith('DATA '):
            raise ValueError(f'Unexpected measurement reply: {reply!r}')
        value = int(reply[5:])
        if not 0 <= value <= 1023:
            raise ValueError('ADC value outside 0–1023')
        return value

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', default='COM5')
    parser.add_argument('--cycles', type=int, default=3)
    parser.add_argument('--min-delta', type=float, default=25,
                        help='Minimum LED-on rise in raw ADC counts (default 25)')
    args = parser.parse_args()
    if args.cycles < 1 or args.min_delta <= 0:
        parser.error('cycles and min-delta must be positive')
    destination = Path(__file__).resolve().parent/'results'/datetime.now().strftime('%Y%m%d_%H%M%S_%f')
    destination.mkdir(parents=True)
    report = {'started_utc': datetime.now(timezone.utc).isoformat(),
              'source':'physical_usb', 'port':args.port, 'checks':[], 'cycles':[],
              'criteria':{'minimum_rise_adc':args.min_delta,'noise_multiplier':6,
                          'recovery_tolerance':'max(50 ADC, 40% of measured rise)'},
              'error':None}
    samples = []
    started = time.monotonic()
    board = None
    bench = None
    def check(name, passed, details):
        report['checks'].append({'name':name, 'passed':bool(passed), 'details':details})
        print(('PASS' if passed else 'FAIL')+': '+name+' — '+details, flush=True)
    def measure(pwm, label):
        bench.expect(f'LED {pwm}', f'OK LED {pwm}')
        time.sleep(0.7)
        values = []
        for _ in range(25):
            value = bench.read()
            values.append(value)
            samples.append({'elapsed_s':round(time.monotonic()-started,4),
                            'timestamp_utc':datetime.now(timezone.utc).isoformat(),
                            'phase':label, 'pwm':pwm, 'raw_adc':value})
            time.sleep(0.02)
        return {'median':statistics.median(values),'stddev':statistics.pstdev(values)}
    try:
        board = serial.Serial(args.port,115200,timeout=2,write_timeout=2)
        time.sleep(2)
        board.reset_input_buffer()
        bench = Bench(board)
        bench.expect('PING','OK PONG')
        check('USB request/reply',True,'PING acknowledged')
        for command,expected in [('UNKNOWN','ERR COMMAND'),('LED -1','ERR RANGE'),
                                 ('LED 256','ERR RANGE'),('LED abc','ERR RANGE'),
                                 ('X'*50,'ERR LENGTH')]:
            bench.expect(command,expected)
            check('Reject '+command[:12],True,'Explicit error reply received')
        bench.expect('PING','OK PONG')
        check('Parser recovery',True,'Valid command accepted after invalid/overlong input')
        for cycle in range(1,args.cycles+1):
            off = measure(0,f'cycle_{cycle}_off')
            on = measure(255,f'cycle_{cycle}_on')
            recovered = measure(0,f'cycle_{cycle}_recovery')
            rise = on['median']-off['median']
            threshold = max(args.min_delta,6*max(off['stddev'],on['stddev'],recovered['stddev']))
            drift = abs(recovered['median']-off['median'])
            tolerance = max(50,0.4*max(rise,0))
            report['cycles'].append({'cycle':cycle,'off':off,'on':on,'recovery':recovered,
                'rise_adc':rise,'required_rise_adc':threshold,'recovery_error_adc':drift})
            check(f'Cycle {cycle}: optical response',rise>=threshold,
                  f'on-minus-off={rise:.1f} ADC; required={threshold:.1f}')
            check(f'Cycle {cycle}: return to baseline',drift<=tolerance,
                  f'baseline change={drift:.1f} ADC; allowed={tolerance:.1f}')
        for pwm in [0,64,128,192,255]:
            measure(pwm,f'sweep_{pwm}')
        bench.expect('LED 255','OK LED 255')
        time.sleep(5.5)  # Deliberately withhold commands to exercise the LED watchdog.
        watchdog_values = [bench.read() for _ in range(10)]
        watchdog_median = statistics.median(watchdog_values)
        reference = measure(0,'watchdog_reference')['median']
        bright = measure(255,'watchdog_bright_reference')['median']
        optical_margin = max(args.min_delta,6*off['stddev'])
        identifiable = bright-reference >= optical_margin
        passed = identifiable and abs(watchdog_median-reference)<=max(50,0.4*(bright-reference))
        check('Idle watchdog: optical off state',passed,
              f'idle={watchdog_median:.1f}, off={reference:.1f}, on={bright:.1f} ADC; '
              'requires distinguishable on/off levels')
    except (serial.SerialException,TimeoutError,ValueError,RuntimeError,OSError) as error:
        report['error']=str(error)
        print('ERROR:',error,flush=True)
    except KeyboardInterrupt:
        report['error']='Interrupted by operator'
    finally:
        if bench:
            try:
                bench.expect('LED 0','OK LED 0')
            except Exception:
                pass  # Firmware also turns the LED off after five idle seconds.
        if board:
            board.close()
        report['overall']='ERROR' if report['error'] else (
            'PASS' if report['checks'] and all(c['passed'] for c in report['checks']) else 'FAIL')
        (destination/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
        with (destination/'measurements.csv').open('w',newline='') as stream:
            writer=csv.DictWriter(stream,fieldnames=['elapsed_s','timestamp_utc','phase','pwm','raw_adc'])
            writer.writeheader()
            writer.writerows(samples)
        if samples:
            fig,(ax,control)=plt.subplots(2,1,sharex=True,figsize=(10,6),height_ratios=[3,1])
            ax.plot([s['elapsed_s'] for s in samples],[s['raw_adc'] for s in samples],lw=1)
            ax.set(ylabel='Light reading (ADC)',ylim=(0,1023),title='Physical LED / photoresistor test')
            control.step([s['elapsed_s'] for s in samples],[s['pwm'] for s in samples],where='post')
            control.set(ylabel='PWM',xlabel='Elapsed time (s)',ylim=(-5,260))
            ax.grid(alpha=.3)
            fig.tight_layout()
            fig.savefig(destination/'response.png',dpi=160)
            plt.close(fig)
        lines=['# Physical hardware test report','',f'Overall: **{report["overall"]}**','',
               'Source: physical USB readings. Values are relative ADC counts, not lux.','']
        lines += [f'- {"PASS" if c["passed"] else "FAIL"}: {c["name"]}: {c["details"]}' for c in report['checks']]
        if report['error']:
            lines += ['', 'Error: '+report['error']]
        (destination/'report.md').write_text('\n'.join(lines),encoding='utf-8')
        print('\nOverall:',report['overall'],'\nSaved:',destination,flush=True)
    return 2 if report['error'] else (0 if report['overall']=='PASS' else 1)

if __name__=='__main__':
    raise SystemExit(main())
