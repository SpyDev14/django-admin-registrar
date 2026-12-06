# Inspired by SpaceStation14 CVarDef
from dataclasses import dataclass, is_dataclass
from typing import (
	Callable, Generic, Mapping, NoReturn, Sequence, TypeAlias,
	TypeVar, Self, overload, Any, TYPE_CHECKING, cast
)
from copy import copy
import logging

from django.contrib.admin import ModelAdmin
from django.conf import settings as django_settings
import django.contrib.admin

from admin_registrar.internal.unset import UNSET, UnsetT
from admin_registrar.internal.types import one_or_seq_to_seq, ReadOnlySet
from admin_registrar.internal import typename
from admin_registrar.internal.verbose import verb_list
from admin_registrar.types import DefaultAdminsResolver, AdminRegistry
from admin_registrar.utils.importing import import_object

if TYPE_CHECKING:
	from admin_registrar.dataclasses import RegisteringLogColors


_CONFIG_DICT_NAME = 'ADMIN_REGISTRAR'
def _get_config_dict() -> dict[str, Any]:
	"""ALLOWED INTERNAL IMPORT"""
	config_dict = (
		getattr(django_settings, _CONFIG_DICT_NAME)
		if hasattr(django_settings, _CONFIG_DICT_NAME)
		else {} # django raise ImproperlyConfigured exc if not set with getattr(.., .., {})
	)

	if not isinstance(config_dict, dict):
		raise TypeError(f"{_CONFIG_DICT_NAME} should be a dict, got: {typename(config_dict)}.")

	for key in config_dict.keys():
		assert isinstance(key, str)

	return config_dict

_T = TypeVar('_T')

class _TypeRef(Generic[_T]):
	def __init__(self, class_or_import_path: type[_T] | str):
		self._class_or_import_path = class_or_import_path

	def resolve(self) -> type[_T]:
		if isinstance(self._class_or_import_path, str):
			return cast(type[_T], import_object(self._class_or_import_path))
		return self._class_or_import_path


class _BaseConfig:
	# Kwarg needs for forbid directly creation (main reason)
	def __init__(self, *, _get_root_config_dict: Callable[[], Mapping[str, Any]]) -> None:
		"""INTERNAL USE ONLY"""
		self.__get_root_config_dict = _get_root_config_dict
		self.__overrides: dict[_CVar, Any] | None = None
		self.__raw_overrides: dict[str, Any] | None = None
		self.__cvars_cache: dict[str, Any] = {}

	def __copy__(self) -> Self:
		cls = type(self)
		instance = cls(_get_root_config_dict=self.__get_root_config_dict)
		if self.__overrides:
			instance.__overrides = self.__overrides.copy()
		return instance

	def __invalidate_cache(self, cvar: "_CVar[_T]"):
		self.__cvars_cache.pop(str(cvar), None)

	def __set_override(self, cvar: "_CVar[_T]", value: _T):
		if self.__overrides is None:
			self.__overrides = {}

		# and for context: i add CVar._validate_value TOO long time ago before
		# overriding was add
		cvar._validate_value(value)
		self.__overrides[cvar] = value
		self.__invalidate_cache(cvar)

	def __set_override_by_raw(self, cvar: "_CVar[_T]", raw_value: Any):
		if self.__overrides is None:
			self.__overrides = {}

		value = cvar._process_raw(raw_value)
		self.__set_override(cvar, value)

	def with_raw_overrides(self, overrides: Mapping["_CVar[Any]", Any]):
		"""
		Makes a config copy with given raw overrides. "Raw" means it's will be
		processed, like in `settings.py`.

		Example:
		```python
			class Config:
				HIDEN_ADMIN: CVar[type[ModelAdmin]] = CVar(
					processers=[importable_processer], ...)
				ADMIN_REGISTRY: CVar[type[...]] = CVar(
					processers=[importable_processer], ...)
				SOMETHING: CVar[int] = CVar(...)


			config.HIDEN_ADMIN # <class 'HidenAdmin'>
			config.ADMIN_REGISTRY # (admin.site from django)
			config.SOMETHING # 5

			new_config = config.with_raw_overrides({
				Config.HIDEN_ADMIN: "tests.admin.TestHidenAdmin",
				Config.SOMETHING: 42, # Have no processers, so can be everywhere
			}).with_overrides({ # can be combined with direct overrides
				Config.ADMIN_REGISTRY: test_registry,
				Config.SOMETHING: 42, # Have no processers, so can be everywhere
			}),
			new_config.HIDEN_ADMIN # <class 'TestHidenAdmin'>
			new_config.ADMIN_REGISTRY # (test_registry)
			new_config.SOMETHING # 42
		```
		"""
		instance = copy(self)

		for cvar, raw_value in overrides.items():
			instance.__set_override_by_raw(cvar, raw_value)

		return instance

	def with_overrides(self, overrides: Mapping["_CVar[Any]", Any]) -> Self:
		"""
		Makes a config copy with given overrides without value processing.

		Example:
		```python
			class Config:
				HIDEN_ADMIN: CVar[type[ModelAdmin]] = CVar(
					processers=[importable_processer], ...)
				ADMIN_REGISTRY: CVar[type[...]] = CVar(
					processers=[importable_processer], ...)
				SOMETHING: CVar[int] = CVar(...)


			config.HIDEN_ADMIN # <class 'HidenAdmin'>
			config.ADMIN_REGISTRY # (admin.site from django)
			config.SOMETHING # 5

			new_config = config.with_overrides({
				Config.HIDEN_ADMIN: TestHidenAdmin,
				Config.SOMETHING: 42, # Have no processers, so can be everywhere
			}).with_raw_overrides({ # can be combined with prepared overrides
				Config.ADMIN_REGISTRY: "tests.admin.test_registry",
				Config.SOMETHING: 42, # Have no processers, so can be everywhere
			}),
			new_config.HIDEN_ADMIN # <class 'TestHidenAdmin'>
			new_config.ADMIN_REGISTRY # (test_registry)
			new_config.SOMETHING # 42
		```
		"""
		instance = copy(self)

		for cvar, value in overrides.items():
			instance.__set_override(cvar, value)

		return instance

	def _get_override_for_cvar(self, cvar: "_CVar[_T]") -> _T | UnsetT:
		"""ALLOWED USE IN `_CVar`"""
		if not self.__overrides:
			return UNSET
		return self.__overrides.get(cvar, UNSET)

	def _get_raw_for_cvar(self, cvar: "_CVar[_T]") -> Any | UnsetT:
		"""ALLOWED USE IN `_CVar`"""
		key = str(cvar)
		if self.__raw_overrides is not None and key in self.__raw_overrides:
			return self.__raw_overrides[key]

		return self.__get_root_config_dict().get(key, UNSET)

	def _get_cvar_value_from_cache(self, cvar: "_CVar[_T]") -> _T | UnsetT:
		"""ALLOWED USE IN `_CVar`"""
		return self.__cvars_cache.get(str(cvar), UNSET)

	def _set_cvar_cache(self, cvar: "_CVar[_T]", value: _T):
		"""ALLOWED USE IN `_CVar`"""
		self.__cvars_cache[str(cvar)] = value

	@classmethod
	def _get_cvar_names(cls) -> set[str]:
		"""ALLOWED INTERNAL IMPORT"""
		return {
			attr_name for attr_name in dir(cls)
			if not attr_name.startswith('_') and
			isinstance(getattr(cls, attr_name), _CVar)
		}

# MARK: CVar def
@dataclass
class _CVarInfo:
	name: str

_CVarProcessor: TypeAlias = Callable[[Any, _CVarInfo], Any | NoReturn]
_CVarValidator: TypeAlias = Callable[[Any, _CVarInfo], None | NoReturn]

# TODO: add implicit type-check based on Generic annotation (CVar[...])
# How to do:
# 1. If implicit_type_check is False - do nothing
# 2. Gets config class (next named owner)
# 3. Try get owner.__annotations__[self.name] (next named annotation)
# 4. If not exists: raise exception and requere add annotation or explicit
#    type-check, or set implicit_type_check kwarg to False
# 5. If len(annotation.__args__) != 1: raise
# 6. Expected type is annotation.__args__[0] (next named as expected_type)
# 7. If expected_type is `GenericAlias` ...
#    TODO: type[...], Sequence[...] and other returns GenericAlias
class _CVar(Generic[_T]):
	@overload
	def __init__(self, *,
		default: _T,
		processors: Sequence[_CVarProcessor] = (),
		validators: Sequence[_CVarValidator]): ...
	@overload
	def __init__(self, *,
		default_factory: Callable[[], _T],
		processors: Sequence[_CVarProcessor] = (),
		validators: Sequence[_CVarValidator]): ...
	@overload
	def __init__(self, *,
		raw_default: Any,
		processors: Sequence[_CVarProcessor],
		validators: Sequence[_CVarValidator]): ...

	def __init__(self,
		*,
		default: _T | UnsetT = UNSET, # if value immutable (bool, int, str, etc.)
		default_factory: Callable[[], _T] | None = None, # if value mutable (recommended in regular case)
		raw_default: Any | None = None, # if circular import problem
		# process given raw value. doesn't need for some bool, int and other.
		processors: Sequence[_CVarProcessor] = (),
		# validate CVar get_value result is correct: check type, check value, etc.
		validators: Sequence[_CVarValidator],
		# TODO: idea describet above
		# implicit_type_check: bool = True,
	) -> None:
		match (sum((default is not UNSET, default_factory is not None, raw_default is not None))):
			case 0: raise ValueError(f"Default value for CVar should be specified.")
			case 1: pass
			case _: raise ValueError(f"Default value for CVar should be specified at singe time.")

		self._default = default
		self._default_factory = default_factory
		self._processors = processors
		self._validators = validators
		self._raw_default = raw_default
		self._name = "" # will be set after __init__ in __set_name__ if in class

	def __set_name__(self, owner: type, name: str):
		if not issubclass(owner, _BaseConfig):
			raise TypeError("CVar-s can be defined only in Config class")
		self._name = name

	def __str__(self):
		assert len(self._name) > 0
		return self._name

	def _get_info(self) -> _CVarInfo:
		return _CVarInfo(name=self._name)

	def _process_raw(self, raw: Any) -> _T:
		value = raw
		for process in self._processors:
			value = process(value, self._get_info())
		return cast(_T, value)

	def _validate_value(self, value: _T) -> None:
		"""ALLOWED USE IN `_BaseConfig`"""
		for validate in self._validators:
			validate(value, self._get_info())

	def _get_default_value(self) -> _T:
		if self._default is not UNSET:
			assert self._raw_default is None
			assert self._default_factory is None
			return self._default

		if self._default_factory is not None:
			assert self._default is UNSET
			assert self._raw_default is None
			return self._default_factory()

		assert self._default is UNSET
		assert self._default_factory is None
		return self._process_raw(self._raw_default)

	def _get_value(self, cfg: _BaseConfig) -> _T:
		override = cfg._get_override_for_cvar(self)
		if override is not UNSET:
			return override

		raw = cfg._get_raw_for_cvar(self)
		value = (
			self._process_raw(raw)
			if raw is not UNSET else
			self._get_default_value()
		)

		self._validate_value(value)
		return value

	@overload
	def __get__(self, instance: None, owner: type) -> Self: ...
	@overload
	def __get__(self, instance: object, owner: type) -> _T: ...
	def __get__(self, instance: object | None, owner: type) -> Self | _T:
		if instance is None:
			return self
		assert isinstance(instance, _BaseConfig)

		cache_value = instance._get_cvar_value_from_cache(self)
		if cache_value is not UNSET:
			return cache_value

		value = self._get_value(instance)
		instance._set_cvar_cache(self, value)
		return value

	def __set__(self, instance: object, value: Any) -> NoReturn:
		raise AttributeError(
			f"CVar-s can't be set from instance, use Config."
			f"{_BaseConfig.with_overrides.__name__}() method to create copy"
			" of config with local override."
		)

# MARK: Errors
# Special errors for processors & validators
class CVarTypeError(TypeError):
	"""ALLOWED INTERNAL IMPORT"""
	pass

class CVarValueError(ValueError):
	"""ALLOWED INTERNAL IMPORT"""
	pass

# MARK: Processors
def _importable_processor(raw, cvar: _CVarInfo):
	if not isinstance(raw, str):
		raise CVarTypeError(f"{cvar.name} should be a string, got: {typename(raw)}.")

	try: return import_object(raw)
	except ImportError as ex:
		raise CVarValueError(f"{cvar.name} should be a dotted module path to exists object, import is failed. Got: {raw}.") \
			from ex

# maybe refactor to processors pipeline?
# - add processors: Sequence[Callable[[Any], Any]]
# - remove default_factory, use raw_default + process_factory
# Example:
# SOME_OPTION: _CVar[Colors] = _CVar(
#     raw_default='some.module.get_default_colors',
#     processors=[
#         import_string_processor,
#         process_factory,
#         DataclassProcessor(Colors),
#     ])
# (i leave its here, because i add a pipeline, but no use them how i want)

def _importable_factory_processor(raw, cvar: _CVarInfo):
	factory = _importable_processor(raw, cvar)
	if not callable(factory):
		raise CVarTypeError(f"{cvar.name} should be factory (callable), got: {typename(factory)}.")

	return factory()

def _dataclass_processor(dataclass_ref: _TypeRef[_T]):
	def processor(raw, cvar: _CVarInfo):
		base_raw_err_msg = f"{cvar.name} should be Mapping[str, Any]"
		if not isinstance(raw, Mapping):
			raise CVarTypeError(f"{base_raw_err_msg}, got: {typename(raw)}.")

		for i, (key, _) in enumerate(raw.items()):
			if not isinstance(key, str): raise CVarTypeError(
				f"{base_raw_err_msg}, got mapping where key type is {typename(key)} (key position is {i})."
			)
		params: Mapping[str, Any] = raw

		cls = dataclass_ref.resolve()
		# different (raise/assert): raw specified by user, dataclass specified here, in Config definition
		# reminder for readers: assert does'nt work in production (`python -O`)
		assert isinstance(cls, type) and is_dataclass(cls)

		return cls(**params)
	return processor

def _logging_level_processor(raw, cvar: _CVarInfo) -> int:
	if not isinstance(raw, (str, int)):
		raise CVarTypeError(f"{cvar.name} should be str or int, got: {typename(raw)}.")

	if isinstance(raw, int):
		return raw

	if (level := logging.getLevelNamesMapping().get(raw)) is None:
		raise CVarValueError(f"Logging level by name \"{raw}\" does not exists.")

	return level

# MARK: Validators
_ClassOrTupleOrRef: TypeAlias = type | _TypeRef | tuple[type | _TypeRef, ...]
@overload
def _resolve_class_or_tuple_or_ref(class_or_tuple_or_ref: type | _TypeRef) -> type: ...
@overload
def _resolve_class_or_tuple_or_ref(class_or_tuple_or_ref: tuple[type | _TypeRef, ...]) -> tuple[type, ...]: ...
def _resolve_class_or_tuple_or_ref(class_or_tuple_or_ref: _ClassOrTupleOrRef):
		arg = class_or_tuple_or_ref

		if isinstance(arg, type):
			return arg
		if isinstance(arg, _TypeRef):
			return arg.resolve()

		if not isinstance(arg, tuple):
			raise TypeError(f"Await tuple, got: {typename(arg)}")

		if len(arg) == 0:
			return ()

		classes = []
		for type_or_ref in arg:
			if isinstance(type_or_ref, type):
				classes.append(type_or_ref)
			elif isinstance(type_or_ref, _TypeRef):
				classes.append(type_or_ref.resolve())
			else:
				raise TypeError(f"Await TypeRef or type, got: {typename(type_or_ref)}")

		return tuple(classes)

def _validate_is_instance(class_or_tuple_or_ref: _ClassOrTupleOrRef):
	def validator(value: Any, cvar: _CVarInfo):
		class_or_tuple = _resolve_class_or_tuple_or_ref(class_or_tuple_or_ref)

		if isinstance(value, class_or_tuple):
			return

		classes = map(typename, one_or_seq_to_seq(type, class_or_tuple))
		raise CVarTypeError(f"{cvar.name} should be {verb_list(classes)}, got: {typename(value)}.")
	return validator

def _validate_is_subclass(class_or_tuple_or_ref: _ClassOrTupleOrRef):
	def validator(value: Any, cvar: _CVarInfo):
		_validate_is_instance(type)(value, cvar)
		class_or_tuple = _resolve_class_or_tuple_or_ref(class_or_tuple_or_ref)

		if issubclass(value, class_or_tuple):
			return

		classes = map(typename, one_or_seq_to_seq(type, class_or_tuple))
		raise CVarTypeError(f"{cvar.name} should be subclass of {verb_list(classes)}, got: {typename(value)}.")
	return validator

def _validate_value_in(enum: ReadOnlySet[_T]):
	def validator(value, cvar: _CVarInfo):
		if value not in enum:
			raise CVarValueError(f"{cvar.name} should be in {{{', '.join(map(str, enum))}}}, got: {value}.")
	return validator


# MARK: Config def
_RegisteringLogColorsTypeRef = _TypeRef["RegisteringLogColors"](
	'admin_registrar.dataclasses.RegisteringLogColors')

class Config(_BaseConfig):
	ADMINS_FOR_MODELS: _CVar[Any] = _CVar(
		default_factory=dict,
		validators=[])
	"""Default admins for models. Named just "Admins for models" for shorter name"""
	DEFAULT_ADMINS_RESOLVER: _CVar[DefaultAdminsResolver] = _CVar(
		raw_default='admin_registrar.resolvers.first_match_resolver',
		processors=[_importable_processor],
		validators=[_validate_is_instance(DefaultAdminsResolver)])
	HIDDEN_ADMIN_CLASS: _CVar[type[ModelAdmin]] = _CVar(
		raw_default='admin_registrar.admin.HiddenAdmin',
		processors=[_importable_processor],
		validators=[_validate_is_subclass(ModelAdmin)])
	ENABLE_COLORED_LOGS: _CVar[bool] = _CVar(
		default=True,
		validators=[_validate_is_instance(bool)])
	# I just like justify configurations
	REGISTERING_LOG_COLORS: _CVar["RegisteringLogColors"] = _CVar(
		raw_default={},
		processors=[_dataclass_processor(_RegisteringLogColorsTypeRef)],
		validators=[_validate_is_instance(_RegisteringLogColorsTypeRef)])
	REGISTERING_LOG_LEVEL: _CVar[int] = _CVar(
		# factory way used because django settings can be overrided (like in tests)
		# after this conf.py was imported
		default_factory=lambda: logging.DEBUG if django_settings.DEBUG else logging.INFO,
		processors=[_logging_level_processor],
		validators=[_validate_is_instance(int)])
	ADMIN_REGISTRY: _CVar[AdminRegistry] = _CVar(
		default=django.contrib.admin.site,
		processors=[_importable_processor],
		validators=[_validate_is_instance(AdminRegistry)])

# MARK: Public API
config = Config(_get_root_config_dict=_get_config_dict)
