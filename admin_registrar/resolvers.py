from typing import Any, Iterable, Mapping, cast
from abc import ABC, abstractmethod

from django.contrib.admin import ModelAdmin
from django.db.models import Model

from admin_registrar.internal.warnings import deprecated
from admin_registrar.internal import typename
from admin_registrar.utils.importing import import_admin_class, import_model_class, import_object
from admin_registrar.types import ModelOrMixinClass


@deprecated("Use first_match_resolver instead. Will be removed at v1.0.0")
def first_mro_match_resolver(model_class: type[Model], default_admins_for_models: Any) -> type[ModelAdmin]:
	base_err_msg = (
		f"given default_admins_for_models for "
		f"{first_mro_match_resolver.__name__} "
		f"should be Mapping[str, str]"
	)

	if not isinstance(default_admins_for_models, Mapping):
		raise TypeError(f"{base_err_msg}, got: {typename(default_admins_for_models)}.")

	parsed = {}
	for i, (key, value) in enumerate(default_admins_for_models.items()):
		if not isinstance(key, str):
			raise TypeError(f"{base_err_msg}, got mapping where key is {typename(key)} (position is {i}).")
		if not isinstance(value, str):
			raise TypeError(f"{base_err_msg}, got mapping where value is {typename(value)} (position is {i}).")

		parsed[import_model_class(key)] = import_admin_class(value)

	for cls in model_class.mro():
		if not issubclass(cls, Model):
			continue  # model can nest some mixins
		if cls in parsed:
			return parsed[cls]
	return ModelAdmin


class BaseSelector(ABC):
	@abstractmethod
	def is_match(self, model_class: type[Model]) -> bool: ...

class IsSubclassRule(BaseSelector):
	__slots__ = ("_type",)
	def __init__(self, type: ModelOrMixinClass):
		self._type = type

	def is_match(self, model_class: type[Model]) -> bool:
		return issubclass(model_class, self._type)

class BaseCombinator(BaseSelector):
	__slots__ = ("_left", "_right")
	def __init__(self, left: BaseSelector, right: BaseSelector):
		self._left = left
		self._right = right

class AndCombinator(BaseCombinator):
	def is_match(self, model_class: type[Model]) -> bool:
		return self._left.is_match(model_class) and self._right.is_match(model_class)


def parse_selector(raw: str) -> BaseSelector:
	_AND_COMBINATOR = "+"

	# NOTE: rework when add other combinators
	models: list[ModelOrMixinClass] = []
	import_paths: Iterable[str] = (p.strip() for p in raw.split(_AND_COMBINATOR))
	for i, path in enumerate(import_paths):
		if len(path) == 0:
			raise ValueError(f"Got empty path at {i} token. Raw is: {raw}.")

		imported = import_object(path)
		if not isinstance(imported, type):
			raise ValueError(f"Awaited Model or mixin class, import {path} returns: {typename(imported)}.")

		models.append(imported)

	if len(models) == 0:
		raise ValueError(f"Awaited Model or mixin class import path, got empty string.")
	if len(models) == 1:
		return IsSubclassRule(models[0])

	out_selector = AndCombinator(IsSubclassRule(models[0]), IsSubclassRule(models[1]))
	for i in range(2, len(models)-1):
		# left / right arg position does not matter
		# but isinstance at first works faster
		out_selector = AndCombinator(models[i], out_selector)

	return out_selector


def first_match_resolver(model_class: type[Model], admins_for_models: Any):
	base_err_msg = (
		f"given default_admins_for_models for "
		f"{first_match_resolver.__name__} "
		f"should be Mapping[str, str] or Iterable[tuple[str, str]]"
	)

	if not isinstance(admins_for_models, (Iterable, Mapping)):
		raise TypeError(f"{base_err_msg}, got: {type(admins_for_models)}.")

	raw_admins_for_models: Iterable[tuple[str, str]] = cast(
		# else IDE annotation is "ItemsView | Iterable[tuple[str, str]]"
		Iterable[tuple[str, str]],
		admins_for_models.items()
		if isinstance(admins_for_models, Mapping)
		else admins_for_models
	)

	parsed: Iterable[tuple[BaseSelector, type[ModelAdmin]]] = (
		(parse_selector(model_raw_selector), import_admin_class(admin_import_path))
		for model_raw_selector, admin_import_path in raw_admins_for_models
	)

	# TODO: choose better variant
	# for model_raw_selector, admin_import_path in raw_admins_for_models:
	# 	model_selector = parse_selector(model_raw_selector)
	# 	admin_class = import_admin_class(admin_import_path)

	# 	parsed.append((model_selector, admin_class))

	for selector, admin_class in parsed:
		if selector.is_match(model_class):
			return admin_class

	return ModelAdmin
