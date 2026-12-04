import sys
import unittest
from pathlib import Path
from typing import List, Optional

# Ensure package paths
repo_root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(repo_root / 'source/packages'))
sys.path.insert(0, str(repo_root))

from source.tests import setup_mocks
setup_mocks.install_mocks()

from ccai.errors.exceptions import SemanticError

from ccai.arcli import CliRunner, decorators
from ccai.arcli.model.fields.optionfield import OptionMode
from ccai.arcli.model.parameters.booleanparameter import BooleanParameter
from ccai.arcli.model.parameters.integerparameter import IntegerParameter
from ccai.arcli.model.parameters.listofintegerparameter import ListOfIntegerParameter
from ccai.arcli.model.parameters.stringparameter import StringParameter
from ccai.arcli.model.parameters.validators import Custom


class TestTokenStateBetweenInvocations(unittest.TestCase):
    """
        Regression for MYT-328: field tokens survived between invocations of the
        same command object.
    """

    def _build(self, captured: List):
        @decorators.option("--name", default="dflt")
        @decorators.option("--tag", mode=OptionMode.Multiple)
        @decorators.entry("app")
        def main(name: str, tag: Optional[List[str]]):
            captured.append((name, list(tag) if tag is not None else None))
            return

        return main

    def test_second_invocation_with_same_option_succeeds(self):
        captured = []
        cmd = self._build(captured)
        runner = CliRunner()
        runner.invoke(cmd, ["--name", "a", "--tag", "x"])
        # Used to raise SemanticError('Duplicate token for flag --name.')
        result = runner.invoke(cmd, ["--name", "b", "--tag", "y"])
        self.assertEqual(result.exit_code, 0)
        self.assertEqual(captured[-1], ("b", ["y"]))
        return

    def test_omitted_option_falls_back_to_default_on_second_invocation(self):
        captured = []
        cmd = self._build(captured)
        runner = CliRunner()
        runner.invoke(cmd, ["--name", "a", "--tag", "x"])
        runner.invoke(cmd, ["--tag", "z"])
        self.assertEqual(captured[-1], ("dflt", ["z"]))
        return

    def test_argument_does_not_leak_into_next_invocation(self):
        captured = []

        @decorators.argument("target", required=False, default="none")
        @decorators.entry("app")
        def main(target: str):
            captured.append(target)
            return

        runner = CliRunner()
        runner.invoke(main, ["first"])
        runner.invoke(main, [])
        self.assertEqual(captured, ["first", "none"])
        return


class TestQuoteUnwrap(unittest.TestCase):
    """
        Regression for MYT-704 (quote part): a lone quote character was unwrapped
        to an empty string.
    """

    def test_lone_double_quote_is_preserved(self):
        self.assertEqual(StringParameter("a", '"').get_value(), '"')
        return

    def test_lone_single_quote_is_preserved(self):
        self.assertEqual(StringParameter("a", "'").get_value(), "'")
        return

    def test_quoted_value_is_still_unwrapped(self):
        self.assertEqual(StringParameter("a", '"abc"').get_value(), "abc")
        return

    def test_quoted_integer_is_still_unwrapped(self):
        self.assertEqual(IntegerParameter("a", "'-7'").get_value(), -7)
        return

    def test_lone_quote_is_not_a_boolean(self):
        with self.assertRaises(ValueError):
            BooleanParameter("a", '"').get_value()
        return

    def test_custom_lone_quote_is_preserved(self):
        ptype = Custom(lambda val: val)
        self.assertEqual(ptype("a", "'").get_value(), "'")
        return


class TestNegativeNumberOptionValue(unittest.TestCase):
    """
        Regression for MYT-704 (parser part): a negative number given as the
        separate value of an option that expects a number was rejected.
    """

    def test_negative_integer_option_value_with_space(self):
        captured = []

        @decorators.option("--offset", ptype=IntegerParameter, default=0)
        @decorators.entry("app")
        def main(offset: int):
            captured.append(offset)
            return

        main(args=["--offset", "-5"])
        self.assertEqual(captured, [-5])
        return

    def test_negative_integer_in_multiple_integer_option(self):
        captured = []

        @decorators.option("--delta", ptype=ListOfIntegerParameter, mode=OptionMode.Multiple)
        @decorators.entry("app")
        def main(delta: List[int]):
            captured.append(delta)
            return

        main(args=["--delta", "-1", "--delta", "2"])
        self.assertEqual(captured, [[-1, 2]])
        return

    def test_registered_flag_after_numeric_option_is_not_a_value(self):
        @decorators.option("--offset", ptype=IntegerParameter, default=0)
        @decorators.option("-1", "--one", alias="one", ptype=IntegerParameter, default=0)
        @decorators.entry("app")
        def main(offset: int, one: int):
            return

        with self.assertRaises(SemanticError):
            main(args=["--offset", "-1"])
        return

    def test_string_option_still_requires_equals_for_dash_value(self):
        @decorators.option("--label", default="x")
        @decorators.entry("app")
        def main(label: str):
            return

        with self.assertRaises(SemanticError):
            main(args=["--label", "-5"])
        return


if __name__ == '__main__':
    unittest.main()
