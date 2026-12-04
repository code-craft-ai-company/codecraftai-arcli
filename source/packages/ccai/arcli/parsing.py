

__author__ = "Myron Walker"
__copyright__ = "Copyright 2025, Code Craft AI LLC"
__credits__ = []

from typing import Dict, OrderedDict, Generator, List, Tuple, Union, TYPE_CHECKING

import collections
import sys


from ccai.errors.exceptions import SemanticError

from ccai.arcli.model.parameters.booleanparameter import BooleanParameter
from ccai.arcli.model.parameters.integerparameter import IntegerParameter
from ccai.arcli.model.parameters.listofintegerparameter import ListOfIntegerParameter

from ccai.arcli.model.fields.argfield import ArgField
from ccai.arcli.model.fields.optionfield import OptionField, OptionMode
from ccai.arcli.model.fields.trapfield import TrapField

from ccai.arcli.interact import InteractionStrategy, prompt_for_input
from ccai.arcli.model.clicontext import CliContext

if TYPE_CHECKING:
    from ccai.arcli.model.command import Command


def split_option_component(cmd: str) -> List[str]:
    """
        Splits a command string into a list of tokens, handling quoted strings and escaped characters.

        :param cmd: The command string to be split.
        
        :return: A list of tokens.
    """
    
    tokens = None

    eq_index = cmd.find("=")

    if eq_index > -1:
        tokens = [cmd[:eq_index], "=", cmd[eq_index + 1:]]
    else:
        tokens = [cmd]

    return tokens


class ProgressiveOptionParser:

    def __init__(self, args: List[str]):
        self._args = args
        self._index_cursor = 0
        self._arg_components = args[1:]
        return

    def parse_parameters_for_command(self, command: "Command", context: CliContext = None) -> OrderedDict[str, Union[ArgField, OptionField]]:
        """
        """

        parameter_table = collections.OrderedDict()

        cname = command.name
 
        # This table is used when matching command line flags with the options they
        # correspond with
        flags_lookup_table = command.flags_lookup_table

        # Process options until we reach something without a flag
        nxtopt_field: OptionField
        for nxtopt_flag, nxtopt_value in self._next_option(flags_lookup_table):
            nxtopt_field = flags_lookup_table[nxtopt_flag]

            if isinstance(nxtopt_field, TrapField):
                nxtopt_field.call_trap_callback()
                sys.exit(0) # We only allow one trap to be hit at any given time, then we exit
            elif nxtopt_value is not None:
                nxtopt_field.fill_token(nxtopt_value)
            else:
                print("Encountered 'None' option token.")

        # Handle missing required options if interaction is allowed
        if context and context.interaction_strategy == InteractionStrategy.ALLOW:
            for option in command.options.values():
                token_missing = option._token is None
                if not token_missing and option.mode in (OptionMode.Multiple, OptionMode.Counter):
                    token_missing = len(option._token) == 0

                if option.required and token_missing and option.default is None:
                     # It's required, hasn't been filled, and has no default
                     prompt_text = option.help if option.help else f"Enter value for {option.alias}"
                     user_input = prompt_for_input(prompt_text)
                     option.fill_token(user_input)

        # Once we reach a component that is not an option match it to
        # args.
        argument_components: List[str] = self._collect_arguments(command)
        argument_fields = [af for af in command.arguments]


        # Arguments are not considered optional, if an argument is not passed then 
        if len(argument_components) > len(command.arguments):
            errmsg = f"The number of arguments provided does not match the number of arguments allowed to the '{cname}' command."
            raise SemanticError(errmsg)
        
        elif len(argument_components) == len(command.arguments):

            for argfield in argument_fields:
                argcomp = argument_components.pop(0)
                argfield.fill_token(argcomp)

        else:

            for argcomp in argument_components:
                argfield = argument_fields.pop(0)
                argfield.fill_token(argcomp)
            
            # All the remaining unfilled arguments must be optional with defaults or we have to
            # fail
            for argfield in argument_fields:
                if argfield.required:
                    if context and context.interaction_strategy == InteractionStrategy.ALLOW:
                        prompt_text = argfield.help if argfield.help else f"Enter value for {argfield.name}"
                        user_input = prompt_for_input(prompt_text)
                        argfield.fill_token(user_input)
                    else:
                        errmsg = "Command has required arguments that were not filled."
                        raise SemanticError(errmsg)

        for param_obj in command.parameters:
            parameter_table[param_obj.alias] =  param_obj

        return parameter_table


    def _collect_arguments(self, command: "Command") -> List[str]:
        """
            Walk through the argument parameters until we encounter a commandline component that
            matches a child group or action name.
        """
        arguments = []

        if not command.has_children:
            # If the command does not have any children, then all the remaining command components
            # are considered arguments.

            while self._index_cursor < len(self._arg_components):

                nxtarg: str = self._arg_components[self._index_cursor]
                arguments.append(nxtarg)

                self._index_cursor += 1

        else:
            # If the command has children, we process command components until we encounder the name
            # of a child command.
            
            while self._index_cursor < len(self._arg_components):

                nxtarg: str = self._arg_components[self._index_cursor]

                if command.has_child_command(nxtarg):
                    break
                
                arguments.append(nxtarg)

                self._index_cursor += 1

        return arguments


    def _next_option(self, flags_lookup_table: Dict[str, OptionField]) -> Generator[OptionField, None, None]:
        """
            Iterate through the options parameters until we encounter a commandline component
            that does not start with '-' or '--', or until we encounter the '--' separator.
        """

        while self._index_cursor < len(self._arg_components):

            nxtarg: str = self._arg_components[self._index_cursor]
            
            # Check for end-of-options separator
            if nxtarg == "--":
                self._index_cursor += 1  # Skip the -- separator
                return
                
            if not nxtarg.startswith("-"):
                return

            nxtopt_flag, nxtopt_value = self._read_option_from_tokens(flags_lookup_table)

            if nxtopt_flag is not None:
                yield nxtopt_flag, nxtopt_value
            else:
                return
            
            self._index_cursor += 1

    def _is_negative_number_value(self, optfield: OptionField, next_arg: str, flags_lookup_table: Dict[str, OptionField]) -> bool:
        """
            Determine if a '-' prefixed token is a negative number given as the value of an
            option that expects a number (``--offset -5``).

            The token is only taken as a value when the option's parameter type is an integer
            type, the token is a '-' followed by decimal digits, and the token is not itself a
            registered flag of the command.

            :param optfield: The option field that is waiting for its value.
            :param next_arg: The command-line component that follows the option flag.
            :param flags_lookup_table: The flags registered for the command being parsed.

            :returns: True when ``next_arg`` should be consumed as the option's value.
        """
        is_number_value = False

        expects_number = isinstance(optfield.ptype, type) and issubclass(optfield.ptype, (IntegerParameter, ListOfIntegerParameter))

        if expects_number and next_arg not in flags_lookup_table:
            digits = next_arg[1:]
            if len(digits) > 0 and digits.isdecimal():
                is_number_value = True

        rtnval = is_number_value
        return rtnval

    def _read_option_from_tokens(self, flags_lookup_table: Dict[str, OptionField]) -> Tuple[str, str]:

        nxtarg: str = self._arg_components[self._index_cursor]

        comp_flag = None
        comp_val = None

        pieces = split_option_component(nxtarg)

        if len(pieces) == 1:
            comp_flag = nxtarg

            if comp_flag not in flags_lookup_table:
                errmsg = f"Unknown option flag: '{comp_flag}'"
                raise SemanticError(errmsg)
            
            optfield = flags_lookup_table[comp_flag]
            if isinstance(optfield, TrapField):
                comp_val = ...
            else:
                if optfield.ptype == BooleanParameter:
                    if comp_flag == optfield.flag_off:
                        comp_val = False
                    else:
                        # Both short and long flags should set to True
                        comp_val = True
                elif optfield.mode == OptionMode.Counter:
                    comp_val = 1
                else:
                    # For other option types, we need to consume the next argument
                    if self._index_cursor + 1 < len(self._arg_components):
                        next_arg = self._arg_components[self._index_cursor + 1]
                        if not next_arg.startswith('-') or self._is_negative_number_value(optfield, next_arg, flags_lookup_table):
                            comp_val = next_arg
                            self._index_cursor += 1  # Consume the next argument
                        else:
                            errmsg = f"Option '{comp_flag}' requires a value"
                            raise SemanticError(errmsg)
                    else:
                        errmsg = f"Option '{comp_flag}' requires a value but none provided"
                        raise SemanticError(errmsg)

        elif len(pieces) == 3 and pieces[1] == '=':
            comp_flag = pieces[0]
            comp_val = pieces[2]

            if comp_flag not in flags_lookup_table:
                errmsg = f"Unknown option flag: '{comp_flag}'"
                raise SemanticError(errmsg)

        else:
            errmsg = f"Parse error processing arg '{nxtarg}'"
            raise SemanticError(errmsg)

        return comp_flag, comp_val

    

    
