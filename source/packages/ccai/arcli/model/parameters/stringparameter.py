

__author__ = "Myron Walker"
__copyright__ = "Copyright 2025, Code Craft AI LLC"
__credits__ = []

from typing import List, Union


from ccai.arcli.model.parameters.parameterbase import ParameterBase


class StringParameter(ParameterBase[str]):

    def __init__(self, alias: str, tvalue: Union[str, List[str]]):
        super().__init__(alias, tvalue)
        return
    
    def get_value(self) -> Union[str, None]:
        
        cval = self._tvalue

        if cval is not None:
            # Handle string values
            if isinstance(cval, str):
                # Only a value WRAPPED in matching quotes is unwrapped.  A
                # lone quote character satisfies startswith AND endswith on
                # its own, and [1:-1] would silently turn it into ''.
                if len(cval) >= 2 and cval[0] == cval[-1] and cval[0] in ('"', "'"):
                    cval = cval[1:-1]
            else:
                # Convert non-string values to string
                cval = str(cval)
        else:
            # No value present; return None (matches the Union[str, None] return annotation)
            cval = None

        return cval
