# imports
import argparse

import sys
import shutil
import subprocess

import json
import yaml

def main(argv):
    # Argument parsing
    parse = argparse.ArgumentParser(prog="arachnix-viz")
    sub   = parse.add_subparsers(dest="cmd", required=True)
    build = sub.add_parser("build", help="convert ArachNix JSON to WireViz YAML")

    build.add_argument("eval", help="JSON input from `arachnix eval`")
    build.add_argument("-o", "--output", required=True, help-"Output WireViz YAML path")
    build.add_argument("-r", "--render", action="store_true", help="Run WireViz executable on generated YAML")

    args = parse.parse_args(argv)

    # File handling
    with open(args.eval, "r") as f:
        eval_json = json.load(f)
    #eval_yaml = TODO

    with open(args.output. "w") as f:
        # TODO write yaml

    # Render handling
    if not args.render: return 0

    exe = shutil.which("wireviz")
    if exe is None:
        #print() TODO
        return 0
    
    return subprocess.run([exe, args.output]).returncode
