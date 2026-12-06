# Django Admin Registrar
> [!note]
> Has russian-localed README: [README-ru.md](https://github.com/SpyDev14/django-admin-registrar/blob/master/README-ru.md)

1. [About the package](#about-the-package)
2. [Roadmap to v1.0](#roadmap-to-v10)

## About the package
The package is designed to simplify registering models in the Django admin panel, specifically for:

1. Minimizing boilerplate code (no more 10 repeated `@register` + `class MyOrderedModelAdmin(OrderedModelAdmin)` for each model)
2. A more global (architectural) task: declaring rules for the admin classes applied to models. That is, instead of remembering every time to use `OrderedModelAdmin` for all subclasses of `OrderedModel`, specify once in the project “use `OrderedModelAdmin` for all subclasses of `OrderedModel`”.

### Before
```python
# admin.py
@register(SiteSettings)
class SiteSettingsAdmin(SingletonAdmin):
    pass

@register(CompanyInfo)
class CompanyInfoAdmin(SingletonAdmin):
    pass

@register(Catalog)
class CatalogAdmin(PagedModelAdmin, MPTTModelAdmin):
    pass

@register(Facility)
class FacilityAdmin(PagedModelAdmin, OrderedModelAdmin):
    pass

# <10 more simple registrations>

class ProductCharacteristicInline(TabularInline):
    model = ProductCharacteristic

@register(Product)
class ProductAdmin(PagedModelAdmin):
    inlines = [ProductCharacteristicInline]

# <remaining registrations>
```

### After
```python
# settings.py
ADMIN_REGISTRAR = {
    # Pairs "Specifier -> Admin class"
    # A specifier is a model or models joined with " + "
    # Order matters: the first matching specifier is used, so
    # composite combinations must come above single ones.
    "ADMINS_FOR_MODELS": {
        # All subclasses of PagedModel and MPTTModel (only for subclasses of both)
        "shared.models.PagedModel + mptt.models.MPTTModel": "shared.admin.PagedMPTTModelAdmin",
        # All subclasses of PagedModel and OrderedModel
        "shared.models.PagedModel + django_ordered_model.models.OrderedModel": "shared.models.OrderedPagedModelAdmin",
        # All subclasses of PagedModel
        "shared.models.PagedModel": "shared.admin.PagedModelAdmin",
        # All subclasses of MPTTModel
        "mptt.models.MPTTModel": "mptt.admin.MPTTModelAdmin",
        # All subclasses of OrderedModel
        "django_ordered_model.models.OrderedModel": "shared.models.OrderedModelAdmin",
        # All subclasses of SingletonModel
        "solo.models.SingletonModel": "solo.admin.SingletonAdmin",
    }
}

# admin.py
registrar = AdminRegistrar(YourAppConfig)

@registrar.exclude_inline
class ProductCharacteristicInline(TabularInline):
    model = ProductCharacteristic

@registrar.set_for_model(Product)
class ProductAdmin(registrar.get_default_for(Product)): #
    inlines = [ProductCharacteristicInline]

registrar.register()
```

### `AdminRegistrar` methods
- `exclude(type[Model])`: excludes the model from registration
- `exclude_from_inline(type[InlineModelAdmin])`: excludes the model used by this inline.
- `set_for_model(type[Model])(type[ModelAdmin])`: A decorator that sets the passed admin class as the concrete class for this model. Otherwise, during registration the “default” admin class will be used (based on `ADMINS_FOR_MODELS`).
- `get_default_admin(type[Model])`: Returns the default admin class for the passed model. Can be used when inheriting in combination with `set_for_model`.

### Hidden models
Sometimes you need URLs for a model in the admin (for example, so it can be created from another model’s form, or to add search to another model’s form drop-down), but you don’t want to clutter the general model list.

To do this, register the model via `HiddenAdmin` (the class can be overridden
in settings) using the `hide` & `hide_from_inline` methods. It will be registered and fully functional (can be created via “+” in another model’s form, etc.), but will not appear in the general list.

`AdminRegistrar` methods:

- `hide(type[Model])`: Similar to `exclude`, but registers the model via `HiddenAdmin`.
- `hide_from_inline(type[InlineModelAdmin])`: Similar to `exclude_from_inline`, but registers the model via `HiddenAdmin`.

### Config parameters
“Raw” is the type expected in `settings.py`. If raw and the resulting type are the same, a dash is shown.

| Parameter | Resulting type | Raw | Default value |
|---|---|---|---|
| `ADMINS_FOR_MODELS` | `Any` (depends on the resolver, `Mapping[str, str]` for the default resolver) | — | `{}` |
| `DEFAULT_ADMINS_RESOLVER` | `DefaultAdminsResolver` | `str` | `"admin_registrar.resolvers.first_match_resolver"` |
| `HIDDEN_ADMIN_CLASS` | `type[ModelAdmin]` | `str` | `"admin_registrar.admin.HiddenAdmin"` |
| `ENABLE_COLORED_LOGS` | `bool` | — | `True` |
| `REGISTERING_LOG_COLORS` | `RegisteringLogColors` | `Mapping[str, Any]` | `{}` (the rest are dataclass defaults) |
| `REGISTERING_LOG_LEVEL` | `int` | `int \| str` | `logging.DEBUG` |
| `ADMIN_REGISTRY` | `AdminRegistry` | `str` | `"django.contrib.admin.site"` |

### Local config overrides
Config values can be overridden locally. For this, the config object has 2 methods:

1. `with_overrides(Mapping[CVar[T], T]) -> Config`: The final value is passed directly; returns a modified copy.
2. `with_raw_overrides(Mapping[CVar, Any]) -> Config`: A “raw” value is passed, which will be converted (works the same as for `settings.py`). Returns a modified copy.

Example:

```python
from admin_registrar import AdminRegistrar
from admin_registrar.conf import config, Config

config.HIDEN_ADMIN    # <class 'HidenAdmin'>
config.ADMIN_REGISTRY # (admin.site from django)
config.SOMETHING      # 5

new_config = config.with_overrides({
	Config.ADMIN_REGISTRY: my_registry,
	Config.SOMETHING: 42,
}).with_raw_overrides({  # Can be combined
	Config.HIDEN_ADMIN: "app.shared.admin.CustomHidenAdmin",
	Config.SOMETHING: 42,  # No difference between raw and final value, so it can be overridden via either method
}),
new_config.HIDEN_ADMIN    # <class 'TestHidenAdmin'>
new_config.ADMIN_REGISTRY # (test_registry)
new_config.SOMETHING      # 42

# Pass the modified config to a specific registrar
registrar = AdminRegistrar(config = new_config)
```

## Roadmap to v1.0
- Add detailed documentation (expand docstrings, add a page on re-docs / equivalent)
- Add automated tests
- Possibly add support for registering multiple applications at once (for example, an `admin.py` in the project folder rather than for a specific app), for convenient work in projects with small apps, so as not to add an explicit `admin.py` with an `AdminRegistrar` created there
- Possibly add admin class generation: a conditional specifier `ModelAAdmin + ModelBAdmin` instead of manually creating `ModelABAdmin`. For example, `MPTTModelAdmin + PagedModelAdmin` would automatically create an admin class inheriting from `MPTTModelAdmin` and `PagedModelAdmin` (`admin_class = type(..., (MPTTModelAdmin, PagedModelAdmin), ...)`) instead of an explicitly created `class PagedMPTTModelAdmin(MPTTModelAdmin, PagedModelAdmin)` in the project.
- Possibly add selection of the admin class based on specifier specificity rather than simply by definition order (already tried, but there is a problem with determining specificity + it is implicit, and explicit is better than implicit)
