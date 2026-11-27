from itertools import count
from typing import Any, Iterable, Mapping, Self, Sequence
from abc import ABC, abstractmethod

from django.utils.module_loading import import_string
from django.contrib.admin import ModelAdmin
from django.db.models import Model

from admin_registrar.internal.itertools import compare_iterables
from admin_registrar.internal.types import Comparable
from admin_registrar.internal import typename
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

		parsed[import_string(key)] = import_string(value)

	for cls in model_class.mro():
		if not issubclass(cls, Model):
			continue  # model can nest some mixins
		if cls in parsed:
			return parsed[cls]
	return ModelAdmin

# Inspired by SpaceStation14 StyleSelector
# class BaseRule(ABC):
# 	@abstractmethod
# 	def is_match(self, model: type[Model]) -> bool: ...

# class IsInstanceRule(BaseRule):
# 	__slots__ = ("_type",)
# 	def __init__(self, type: type[Model]):
# 		self._type = type

# 	def is_match(self, model: type[Model]) -> bool:
# 		return isinstance(model, self._type)

# class BaseOperationRule(BaseRule):
# 	__slots__ = ("_left", "_right")

# 	def __init__(self, left: BaseRule, right: BaseRule):
# 		self._left = left
# 		self._right = right

# class AndRule(BaseOperationRule):
# 	def is_match(self, model: type[Model]) -> bool:
# 		return self._left.is_match(model) and self._right.is_match(model)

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

# Shall be refactored on add other operators
class ModelSelectorSpecificity(Comparable["ModelSelectorSpecificity"]):
	def __init__(self, *, models: Sequence[type[Model]], mixins: Sequence[type[object]]):
		self._models = models
		self._mixins = mixins

	def __eq__(self, value) -> bool:
		return compare_iterables(self._all_models_rule, value._all_models_rule)

	def __gt__(self, other) -> bool:
		if len(self._all_models_rule) > len(other._all_models_rule):
			return True

	@staticmethod
	def _get_model_specificity(model: ModelOrMixinClass) -> int:
		root_type = Model if issubclass(model, Model) else object
		count = 0
		for base in model.mro():
			if base is root_type:
				break
			count += 1
		return count

class ModelSelector:
	def __init__(self, *, all_rule: Sequence[ModelOrMixinClass]):
		self._all_rule = all_rule

	@staticmethod
	def get_help() -> str:
		return """
		Example: models.Model1 + models.Model2 + mixins.SomeMixin
		Will catch model, with bases (models.Model1, models.Model2).
		""".strip()

	AND_OP = "+"
	@classmethod
	def parse(cls, raw: Any) -> Self:
		if not isinstance(raw, str):
			raise TypeError(f"Awaited str, got: {typename(raw)}")

		import_paths: Iterable[str] = (p.strip() for p in raw.split(cls.AND_OP))
		models: Sequence[type[Model]] = []
		for i, path in enumerate(import_paths):
			if len(path) == 0:
				raise ValueError(f"Got empty path at {i} token. Raw is: {raw}.")

			imported = import_string(path)
			if not isinstance(imported, type) or not issubclass(imported, Model):
				raise ValueError(f"Awaited type[Model], import {path} return: {typename(imported)}")

			models.append(imported)

	def is_match(self, model: type[Model]) -> bool: ...
	@property
	def specificity(self) -> ModelSelectorSpecificity:
		# Models:
		# A, B, X, C(A), D(C), E(B)
		# Models specificity:
		# A - 1
		# B - 1
		# C - 2
		# D - 3
		# E - 2
		# Rules specifiety:
		# - "A + B + X" - 3
		# - "D + E" - 5
		# - "D + B" - 4
		# - "C + E" - 4
		# - "C + B" - 3
		# - "A + E" - 3
		# - "A + B" - 2
		# Results:
		...

def specificable_match_resolver_v1(model_class: type[Model], default_admins_for_models: Any):
	pass
