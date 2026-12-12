#!/usr/bin/env python3
"""IR-078C0B7C3B2 active type-presence rejection qualification."""
import base64, csv, json, math, os, sys, tempfile, time
from pathlib import Path
import ci_ir078c0b7c3b1a_shadow as previous
import ci_typed_ir078c0b as census
import ci_typed_ir078c0b7b2 as holdout
ROOT = census.ROOT
ARCH = ROOT / "tests/runtime/selector-architecture-agent"
SRC = ROOT / "tests/runtime/selector-active-agent"
OUT = ROOT / "build/reports/COMPILER-IR-078C0B7C3B2"
prior = previous.prior
base_lifecycle = prior.lifecycle
ACTIVE_INC = (SRC / "Active.inc").read_text()
