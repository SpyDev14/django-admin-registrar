from typing import Any, TypeVar

from django.utils.module_loading import import_string
from django.contrib.admin import ModelAdmin
from django.db.models import Model


_T = TypeVar('_T')

def import_object(import_path: str) -> Any:
	return import_string(import_path)

def import_class(import_path: str, bound: type[_T] = object) -> type[_T]:
	imported = import_object(import_path)
	if not isinstance(imported, type):
		raise TypeError(f"{import_path} should be a type[{bound.__name__}], got: {type(imported)}")

	if not issubclass(imported, bound):
		raise TypeError(f"{import_path} should be a type[{bound.__name__}], got: {imported.__name__}")

	return imported

def import_model_class(import_path: str) -> type[Model]:
	return import_class(import_path, Model)

def import_admin_class(import_path: str) -> type[ModelAdmin]:
	return import_class(import_path, ModelAdmin)
