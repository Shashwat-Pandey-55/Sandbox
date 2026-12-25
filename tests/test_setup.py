"""Checks that the project environment is set up correctly."""

import sys


def test_python_version_is_3_11():
    assert sys.version_info[:2] == (3, 11)


def test_agent_package_can_be_imported():
    import agent

    assert agent.__doc__
