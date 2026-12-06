# Django Admin Registrar
1. [О пакете](#о-пакете)
2. [Дорожная карта к v1.0](#дорожная-карта-к-v10)

## О пакете
Пакет предназначен для упрощения регистрации моделей в админ-панели Django, а именно для:
1. Минимизации boiler-plate кода (никаких 10 повторяющихся `@register` + `class MyOrderedModelAdmin(OrderedModelAdmin)` для каждой модели)
2. Более глобальная (архитектурная) задача: декларация правил применяемых админ-классов для моделей. То есть вместо того, чтобы помнить каждый раз про использование `OrderedModelAdmin` для всех наследников `OrderedModel` один в раз в проекте указать "использовать `OrderedModelAdmin` для всех наследников `OrderedModel`.

### До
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

# <ещё 10 простых регистраций>

class ProductCharacteristicInline(TabularInline):
    model = ProductCharacteristic

@register(Product)
class ProductAdmin(PagedModelAdmin):
    inlines = [ProductCharacteristicInline]

# <остальные регистрации>
```

### После
```python
# settings.py
ADMIN_REGISTRAR = {
    # Пары "Спецификатор -> Админ класс"
    # Спецификатор - это модель или моделей через " + "
    # Порядок важен: берётся первый совпавший спецификатор, поэтому
    # составные комбинации должны идти выше одиночных.
    "ADMINS_FOR_MODELS": {
        # Все наследники PagedModel и MPTTModel (только для наследников от обоих)
        "shared.models.PagedModel + mptt.models.MPTTModel": "shared.admin.PagedMPTTModelAdmin",
        # Все наследники PagedModel и OrderedModel
        "shared.models.PagedModel + django_ordered_model.models.OrderedModel": "shared.models.OrderedPagedModelAdmin",
        # Все наследники PagedModel
        "shared.models.PagedModel": "shared.admin.PagedModelAdmin",
        # Все наследники MPTTModel
        "mptt.models.MPTTModel": "mptt.admin.MPTTModelAdmin",
        # Все наследники OrderedModel
        "django_ordered_model.models.OrderedModel": "shared.models.OrderedModelAdmin",
        # Все наследники SingletonModel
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

### Методы `AdminRegistrar`
- `exclude(type[Model])`: исключает модель из регистрации
- `exclude_from_inline(type[InlineModelAdmin])`: исключит модель используемую этим инлайном.
- `set_for_model(type[Model])(type[ModelAdmin])`: Декоратор, устанавливает переданный админ-класс как конкретный класс для этой модели. В противном случае, при регистрации будет использован админ-класс "по умолчанию" (на основе `ADMINS_FOR_MODELS`).
- `get_default_admin(type[Model])`: Возвращает админ-класс по умолчанию для переданной модели. Можно использовать при наследовании в сочетании с `set_for_model`.

### Скрытые модели
Иногда нужны URL-адреса для модели в адмике (например, чтобы можно было создать её из формы другой модели, или чтобы добавить поиск в drop-down формы другой модели), но вы не хотите засорять ей общий список моделей.

Для этого зарегистрируйте модель через `HiddenAdmin` (класс можно переопределить
в настройках) с помощью методов `hide` & `hide_from_inline`. Она будет зарегистрирована и полностью работоспособна (можно создать через "+" в форме другой модели и т.д.), но не появится в общем списке.

Методы `AdminRegistrar`:
- `hide(type[Model])`: По аналогии с `exclude`, но регистрирует модель через `HiddenAdmin`.
- `hide_from_inline(type[InlineModelAdmin])`: По аналогии с `exclude_from_inline`, но регистрирует модель через `HiddenAdmin`.

### Параметры конфига
"Raw" - это тип, который ожидается в `settings.py`. Если raw и итоговый тип одинаковы - указан прочерк.

| Параметр | Итоговый тип | Raw | Значение по умолчанию |
|---|---|---|---|
| `ADMINS_FOR_MODELS` | `Any` (зависит от резолвера, `Mapping[str, str]` для резолвера по умолчанию) | — | `{}` |
| [`DEFAULT_ADMINS_RESOLVER`] | `DefaultAdminsResolver` | `str` | `"admin_registrar.resolvers.first_match_resolver"` |
| `HIDDEN_ADMIN_CLASS` | `type[ModelAdmin]` | `str` | `"admin_registrar.admin.HiddenAdmin"` |
| `ENABLE_COLORED_LOGS` | `bool` | — | `True` |
| `REGISTERING_LOG_COLORS` | `RegisteringLogColors` | `Mapping[str, Any]` | `{}` (остальное — дефолты dataclass) |
| `REGISTERING_LOG_LEVEL` | `int` | `int \| str` | `logging.DEBUG` |
| `ADMIN_REGISTRY` | `AdminRegistry` | `str` | `"django.contrib.admin.site"` |

### Локальные переопределения конфига
Значения конфига можно локально переопределить. Для этого у объекта конфига есть 2 метода:
1. `with_overrides(Mapping[CVar[T], T]) -> Config`: Передаётся сразу итоговое значение, возвращает изменённую копию.
2. `with_raw_overrides(Mapping[CVar, Any]) -> Config`: Передаётся "сырое" значение, которое будет преобразовано (работает также, как для `settings.py`). Возвращает изменённую копию.

Пример:
```python
from admin_registrar import AdminRegistrar
from admin_registrar.conf import config, Config

config.HIDEN_ADMIN    # <class 'HidenAdmin'>
config.ADMIN_REGISTRY # (admin.site from django)
config.SOMETHING      # 5

new_config = config.with_overrides({
	Config.ADMIN_REGISTRY: my_registry,
	Config.SOMETHING: 42,
}).with_raw_overrides({  # Можно комбинировать
	Config.HIDEN_ADMIN: "app.shared.admin.CustomHidenAdmin",
	Config.SOMETHING: 42,  # Нет разницы между raw и итоговым значением, поэтому можно преопределить через оба метода
}),
new_config.HIDEN_ADMIN    # <class 'TestHidenAdmin'>
new_config.ADMIN_REGISTRY # (test_registry)
new_config.SOMETHING      # 42

# Передаём изменённый конфиг в конкретный регистратор
registrar = AdminRegistrar(config = new_config)
```

## Дорожная карта к v1.0
- Добавить подробную документацию (расширить docstrings, добавить страницу на re-docs / аналоге)
- Добавить автотесты
- Возможно, добавить поддержку регистрации сразу нескольких приложений (например `admin.py` в папке проекта, а не для конкретного приложения), для удобной работы в проектах с маленькими приложениями, чтобы не добавлять явный `admin.py` с созданием там `AdminRegistrar`
- Возможно, добавить генерацию админ-классов: условный спецификатор `ModelAAdmin + ModelBAdmin` вместо ручного создания `ModelABAdmin`. Например, `MPTTModelAdmin + PagedModelAdmin` автоматически создаст админ-класс наследующийся от `MPTTModelAdmin` и `PagedModelAdmin` (`admin_class = type(..., (MPTTModelAdmin, PagedModelAdmin), ...)`) вместо явно созданного в проекте `class PagedMPTTModelAdmin(MPTTModelAdmin, PagedModelAdmin)`.
- Возможно, добавить выбор админ-класса на основе специфичности спецификатора, а не просто по порядку определения (уже пробовал, но есть проблема определения специфичности + это неявно, а явное лучше неявного)
