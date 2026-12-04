"""
    .. module:: enginefactory
        :platform: Darwin, Linux, Unix, Windows
        :synopsis: A pluggable factory for constructing :class:`ProvisioningEngine`
                   instances from a parsed spec.  Tests replace ``engine_factory``
                   with a recorder.

    .. moduleauthor:: Myron Walker <myron.walker@gmail.com>
"""

__author__ = "Myron Walker"
__copyright__ = "Copyright 2026, Code Craft AI LLC"
__credits__ = []


from typing import Any, Callable, Dict, Optional


_engine_factory_override: Optional[Callable[..., Any]] = None


def set_engine_factory(*, factory: Optional[Callable[..., Any]]) -> None:
    """
        Override the engine factory used by the provision subcommands.

        :param factory: A callable taking ``spec`` keyword and returning a
                        ProvisioningEngine-shaped object, or None to restore
                        the default behaviour.
    """
    global _engine_factory_override
    _engine_factory_override = factory
    return


def build_engine(*, spec: Dict[str, Any]) -> Any:
    """
        Construct a :class:`ProvisioningEngine` for the supplied spec.

        Honours any factory installed via :func:`set_engine_factory`.

        No package in the suite registers venue provisioners for the
        ``provision`` commands yet, so without an installed factory there is
        nothing to build an engine from.  That is reported as a
        ``ConfigurationError`` naming what is missing, rather than letting
        ``ProvisioningEngine`` reject an empty registry with an opaque
        schema error.

        :param spec: The parsed spec dictionary.

        :returns: A ProvisioningEngine-shaped object.

        :raises: ConfigurationError
    """
    if _engine_factory_override is not None:
        engine = _engine_factory_override(spec=spec)
        rtnval = engine
        return rtnval

    from ccai.errors.exceptions import ConfigurationError

    venue_kinds = []
    venues = spec.get("venues", []) if isinstance(spec, dict) else []
    if isinstance(venues, list):
        for venue in venues:
            if isinstance(venue, dict) and "kind" in venue:
                kind = str(venue["kind"])
                if kind not in venue_kinds:
                    venue_kinds.append(kind)

    kinds_text = ", ".join(venue_kinds) if len(venue_kinds) > 0 else "(none)"
    err_msg = (
        "No venue provisioners are registered for the 'provision' commands, so no "
        "ProvisioningEngine can be built (venue kinds in the spec: {}).  Install an engine "
        "factory that builds a ProvisioningEngine with a populated CloudProvisionerRegistry "
        "by calling ccai.arcli.commands.provision.enginefactory.set_engine_factory(factory=...) "
        "before running the command."
    ).format(kinds_text)
    raise ConfigurationError(err_msg)
