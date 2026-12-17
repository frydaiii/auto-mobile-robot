"""Operator CLI for U2 laptop mapping (C7 1.1 with additive chargingIntent)."""

from argparse import ArgumentParser
import json
import socket
from uuid import uuid4


def send_operator_command(path: str, request: dict) -> dict:
    with socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET) as peer:
        peer.settimeout(1.0)
        peer.connect(path)
        peer.sendall(json.dumps(request, allow_nan=False).encode('utf-8'))
        return json.loads(peer.recv(16384))


def build_parser() -> ArgumentParser:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('socket', help='laptop_operator.sock inside the private runtime directory')
    actions = parser.add_subparsers(dest='command', required=True)

    for name in ('create-map', 'select-map'):
        sub = actions.add_parser(name)
        sub.add_argument('map_selector')
        sub.add_argument('--request-id', default=None)

    for name in ('start', 'resume', 'inspect-map', 'status'):
        sub = actions.add_parser(name)
        sub.add_argument('--request-id', default=None)

    for name in ('pause', 'stop'):
        sub = actions.add_parser(name)
        sub.add_argument('--request-id', default=None)
        sub.add_argument('--charging-intent', action='store_true', default=False)

    return parser


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    request = {
        'requestId': args.request_id or f'cli-{uuid4().hex[:10]}',
        'command': args.command,
    }
    if hasattr(args, 'map_selector'):
        request['mapSelector'] = args.map_selector
    if getattr(args, 'charging_intent', False):
        request['chargingIntent'] = True
    try:
        outcome = send_operator_command(args.socket, request)
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f'{error}\n')
    print(json.dumps(outcome, sort_keys=True))
    return int(outcome.get('disposition') != 'accepted')
