from itertools import count
from typing import Any, Iterable, Literal, Mapping, Protocol, Self, Sequence, final
from abc import ABC, abstractmethod

from django.utils.module_loading import import_string
from django.contrib.admin import ModelAdmin
from django.db.models import Model

from admin_registrar.internal.itertools import compare_iterables
from admin_registrar.internal.types import Comparable
from admin_registrar.internal import typename
from admin_registrar.utils.importing import import_admin_class, import_model_class, import_object
from admin_registrar.types import ModelOrMixinClass


# TODO: check how works with mixins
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

# @final
# class SelectorSpecificity(Comparable["SelectorSpecificity"]):
# 	# __slots__ = ("_")
# 	def __init__(self, *, types: Sequence[ModelOrMixinClass]):
# 		self._types = types

# 	def _compare(self, other: "SelectorSpecificity") -> Literal[-1, 0, 1]:
# 		left_specificity = sum(map(self._get_model_specificity, self._types))
# 		right_specificity = sum(map(self._get_model_specificity, other._types))

# 		if left_specificity > right_specificity:
# 			return 1
# 		if left_specificity < right_specificity:
# 			return -1

# 		return 0

# 	def __eq__(self, value) -> bool:
# 		if not isinstance(value, SelectorSpecificity):
# 			raise TypeError(f"SelectorSpecificity.__eq__ does not supported for type {typename(value)}")

# 		return self._compare(value) == 0

# 	def __gt__(self, other) -> bool:
# 		if not isinstance(other, SelectorSpecificity):
# 			raise TypeError(f"SelectorSpecificity.__gt__ does not supported for type {typename(other)}")

# 		return self._compare(other) == 1

# 	def __add__(self, other):
# 		if not isinstance(other, SelectorSpecificity):
# 			raise TypeError(f"SelectorSpecificity.__add__ does not supported for type {typename(other)}")

# 		new_types = [*self._models_and_mixins_classess, *other._models_and_mixins_classess]
# 		return SelectorSpecificity(new_types)

class SelectorSpecificity(Comparable["SelectorSpecificity"], Protocol):
	def __add__(self, other: "SelectorSpecificity"): ...

class BaseSelector(ABC):
	@abstractmethod
	def is_match(self, model: Model) -> bool: ...

	@property
	def specificity(self) -> SelectorSpecificity: ...

class IsInstanceRule(BaseSelector):
	__slots__ = ("_type",)
	def __init__(self, type: ModelOrMixinClass):
		self._type = type

	def is_match(self, model: Model) -> bool:
		return isinstance(model, self._type)

	@property
	def specificity(self) -> SelectorSpecificity:
		root_type: type = Model if issubclass(self._type, Model) else object
		count = 0
		for base in self._type.mro():
			if base is root_type:
				break
			count += 1
		return count

class BaseCombinator(BaseSelector):
	__slots__ = ("_left", "_right")
	def __init__(self, left: BaseSelector, right: BaseSelector):
		self._left = left
		self._right = right

	@property
	def specificity(self) -> SelectorSpecificity:
		return self._left.specificity + self._right.specificity

class AndCombinator(BaseCombinator):
	def is_match(self, model: Model) -> bool:
		return self._left.is_match(model) and self._right.is_match(model)

class SelectorParser:
	_AND_COMBINATOR = "+"

	def parse_string(self, raw: str) -> BaseSelector:
		# NOTE: rework when add other combinators
		models: list[ModelOrMixinClass] = []
		import_paths: Iterable[str] = (p.strip() for p in raw.split(self._AND_COMBINATOR))
		for i, path in enumerate(import_paths):
			if len(path) == 0:
				raise ValueError(f"Got empty path at {i} token. Raw is: {raw}.")

			imported = import_string(path)
			if not isinstance(imported, type) or not issubclass(imported, Model):
				raise ValueError(f"Awaited Model or mixin class, import {path} returns: {typename(imported)}")

			models.append(imported)

		if len(models) == 0:
			raise ValueError(f"Awaited Model or mixin class import path, got empty string")
		if len(models) == 1:
			return IsInstanceRule(models[0])

		out_selector = AndCombinator(IsInstanceRule(models[0]), IsInstanceRule(models[1]))
		for i in range(2, len(models)-1):
			# left / right arg position does not matter
			# but isinstance at first works faster
			out_selector = AndCombinator(models[i], out_selector)

		return out_selector

# ModelX1(TimestampedMixin, PagedModel)
# ModelX2(PagedModel, TimestampedMixin)
# "TimestampedMixin" : "TimestampedAdmin"
# "PagedModel" : "PagedModelAdmin"
# ModelX1 -> ModelXAdmin(TimestampedMixinAdmin, PagedModel)
# ModelX2 -> ModelXAdmin(PagedModel, TimestampedMixinAdmin)
# "TimestampedMixin + PagedModel" : "TimestampedPagedModelAdmin"
# ModelX1 -> TimestampedPagedModelAdmin
# ModelX2 -> TimestampedPagedModelAdmin
# ModelB(TimestampedMixin, OrderedModel, UniqueNamedModel)
# ModelB -> TimestampedMixinAdmin
# "OrderedModel" : "OrderedModelAdmin"
# ModelB -> ModelBAdmin(TimestampedMixinAdmin, OrderedModelAdmin)
# "UniqueNamedModel" : "UniqueNamedModelAdmin"
# ModelB -> ModelBAdmin(TimestampedMixinAdmin, OrderedModelAdmin, UniqueNamedModelAdmin)
# "OrderedModel + UniqueNamedModel" : "UniqueNamedOrderedModelAdmin"
# ModelB -> ModelBAdmin(TimestampedMixinAdmin, UniqueNamedOrderedModelAdmin)
# "TimestampedMixin + OrderedModel + UniqueNamedModel" : "TimestampedUniqueNamedOrderedModelAdmin"
# ModelB -> UniqueNamedOrderedModelAdmin
# SpecialOrderedModel(OrderedModel)
# ModelC(TimestampedMixin, SpecialOrderedModel, UniqueNamedModel)
# ModelC -> TimestampedUniqueNamedOrderedModelAdmin
# "SpecialOrderedModel" : "SpecialOrderedModelAdmin"
# ModelC -> ModelC(TimestampedMixinAdmin, SpecialOrderedModelAdmin, UniqueNamedModelAdmin)


def first_match_resolver(model_class: type[Model], default_admins_for_models: Any):
	pass
