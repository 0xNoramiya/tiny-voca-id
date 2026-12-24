"""The package needs data.json, which is compiled from lexicon/ and therefore not stored in git."""
import subprocess
import sys

from setuptools import setup
from setuptools.command.build_py import build_py


class Bangun(build_py):
    def run(self):
        subprocess.run([sys.executable, "scripts/bangun.py"], check=True)
        super().run()


setup(cmdclass={"build_py": Bangun})
