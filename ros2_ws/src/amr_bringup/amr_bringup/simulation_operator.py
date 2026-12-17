"""Operator controls for the opt-in simulation profile."""

from argparse import ArgumentParser
from time import monotonic_ns
import json
import socket


def operate(path, request):
    with socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET) as peer:
        peer.settimeout(1)
        peer.connect(path)
        peer.sendall(json.dumps(request, allow_nan=False).encode())
        return json.loads(peer.recv(16384))


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('socket', help='operator.sock inside the launch runtime directory')
    actions = parser.add_subparsers(dest='op', required=True)
    actions.add_parser('state')
    actions.add_parser('stop')
    mode = actions.add_parser('mode')
    mode.add_argument('mode', choices=('manual', 'autonomous'))
    drive = actions.add_parser('drive')
    drive.add_argument('linear', type=float)
    drive.add_argument('angular', type=float)
    request = vars(parser.parse_args(argv))
    path = request.pop('socket')
    try:
        if request['op'] == 'drive':
            state = operate(path, {'op': 'state'})
            now = monotonic_ns()
            request = {
                'op': 'drive',
                'command': {
                    'gate_epoch': state['gate_epoch'],
                    'mode_generation': state['generation'],
                    'source_mode': 'manual',
                    'sequence': now,
                    'valid_until_ns': now + 250_000_000,
                    'linear': request['linear'],
                    'angular': request['angular'],
                },
            }
        outcome = operate(path, request)
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f'{error}\n')
    print(json.dumps(outcome, sort_keys=True))
    return int('error' in outcome or outcome.get('accepted') is False)
