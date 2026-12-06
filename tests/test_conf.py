from dataclasses import dataclass
from typing import Protocol, runtime_checkable

import pytest

from admin_registrar.conf import (
	_BaseConfig, _CVar, _importable_processor, _validate_is_instance,
	_validate_is_subclass, _dataclass_processor
)


@runtime_checkable
class SomeThing(Protocol):
	def do_something(self): ...

class SomeThingImpl:
	def do_something(self):
		print("Hello")

@dataclass
class SomeData:
	id: int
	message: str

class Config(_BaseConfig):
	SOME_INT: _CVar[int] = _CVar(default=5, validators=[_validate_is_instance(int)])
	SOME_THING_CLS: _CVar[type[SomeThing]] = _CVar(
		raw_default="tests.test_conf.SomeClassImpl",
		processors=[_importable_processor],
		validators=[_validate_is_subclass(SomeThing)])
	SOME_DATA: _CVar[SomeData] = _CVar(
		default_factory=lambda: SomeData(5, "Hello"),
		processors=[_dataclass_processor(SomeData)],
		validators=[_validate_is_instance(SomeData)])

ROOT_DICT = {}

cfg = Config(_get_root_config_dict = lambda: ROOT_DICT)
