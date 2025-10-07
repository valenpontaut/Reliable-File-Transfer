#!/usr/bin/env python3
"""
Common utilities for argument parsing
"""
import argparse

DEFAULT_HOST = "localhost"
DEFAULT_PORT = 8000


def add_common_arguments(parser):
    """Add common arguments to an argument parser"""
    verbosity = parser.add_mutually_exclusive_group()
    verbosity.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="increase output verbosity"
    )
    verbosity.add_argument(
        "-q",
        "--quiet",
        action="store_true",
        help="decrease output verbosity"
    )
    parser.add_argument(
        "-H",
        "--host",
        metavar="",
        dest="host",
        default=DEFAULT_HOST,
        help="server IP address",
    )
    parser.add_argument(
        "-p",
        "--port",
        metavar="",
        dest="port",
        type=int,
        default=DEFAULT_PORT,
        help="server port",
    )


def add_protocol_argument(parser, default="stop-and-wait"):
    """Add protocol argument to an argument parser"""
    parser.add_argument(
        "-r",
        "--protocol",
        dest="protocol",
        default=default,
        choices=["stop-and-wait", "go-back-n"],
        help="error recovery protocol",
    )


def add_file_name_path(parser):
    """Add file name to an argument parser"""
    parser.add_argument(
        "-n",
        "--name",
        metavar="",
        dest="filename",
        help="file name"
      )


def add_source_argument(parser):
    """Add source file path argument to an argument parser"""
    parser.add_argument(
        "-s",
        "--src",
        metavar="",
        dest="src_path",
        required=True,
        help="source file path",
    )


def add_destination_argument(parser):
    """Add destination path argument to an argument parser"""
    parser.add_argument(
        "-d",
        "--dst",
        metavar="",
        dest="dst_path",
        default=".",
        help="destination path"
    )


def create_client_parser(prog_name, description):
    """Create a base parser for client applications (upload/download)"""
    parser = argparse.ArgumentParser(prog=prog_name, description=description)

    add_common_arguments(parser)
    add_file_name_path(parser)
    add_protocol_argument(parser)
    if "upload" in prog_name.lower():
        add_source_argument(parser)
    else:
        add_destination_argument(parser)

    return parser


def add_storage_argument(parser):
    """Add storage directory argument to an argument parser"""
    parser.add_argument(
        "-s",
        "--storage",
        metavar="",
        dest="storage_dir",
        default=".",
        help="directory to store files",
    )


def create_server_parser(prog_name, description):
    """Create a base parser for server applications"""
    parser = argparse.ArgumentParser(
        prog=prog_name,
        description=description,
    )

    add_common_arguments(parser)
    add_storage_argument(parser)

    return parser
