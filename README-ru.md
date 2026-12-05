# Django Admin Registrar
1. О пакете
2. Последние изменения
3. Дорожная карта к v1.0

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

@registrer(Facility)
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
    "ADMINS_FOR_MODELS": {
        # Все наследники PagedModel И MPTTModel
        "shared.models.PagedModel + mptt.models.MPTTModel": "shared.admin.PagedMPTTModelAdmin",
        # Все наследники PagedModel И OrderedModel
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
- `exclude_model(type[Model])`: исключает модель из регистрации
- `exclude_from_inline(type[InlineModelAdmin])`: исключит модель используемую этим инлайном.
- `set_for_model(type[Model])(type[ModelAdmin])`: Декоратор, устанавливает переданный админ-класс как конкретный класс для этой модели. В противном случае, при регистрации будет использован админ-класс "по умолчанию" (на основе `ADMINS_FOR_MODELS`).
- `get_default_admin(type[Model])`: Возвращает админ-класс по умолчанию для переданной модели. Можно использовать при наследовании в сочетании с `set_for_model`.

### Отдельная фича – "скрытые модели"
Если вы хотите добавить эндпоинты для взаимодействия с моделью через админ-панель, но не хотите, чтобы она там отображалась

## Крупный релиз v0.3!
### ✨ Добавлено
- `AdminRegistrar` регистрация теперь выводит предупреждение при попытке регистрации **уже** зарегистрированной модели.
- Добавлен протокол `AdminRegistry`: теперь регистрация и проверка статуса регистрации осуществляется не через прямой доступ к `site` из `django.contrib.admin`, а через абстрактный "админ реестр". Вы можете подменить обращение к `site` (соответствует протоколу, используется напряму) на свою реализацию, соответствующую `AdminRegistry`.
- Добавлен метод `AdminRegistry.defer_registration()`: теперь вы можете запланировать регистрацию на момент вызова вашего `MyAppConfig.ready()` (атрибут `MyAppConfig.ready` будет заменён на спец-прослойку с вызовом `AdminRegistrar.register()`). Ранее вам приходилось добавлять импорт и вызов `register()` в `MyAppConfig.ready()` вручную.
- Добавлена поддержка локальных переопределений для `Config`: теперь вы можете переопределить значение конфига и передать его явно в конструктор `AdminRegistrar` через kwarg-only параметр `config`. Ранее каждый используемый `CVar` дублировался как kwarg-only параметр конструктора `AdminRegistrar`.
- Добавлены system-checks: теперь проверяется, что все ключи в `settings.ADMIN_REGISTRAR` известны, а также что все указанные параметры валидны.

### 🔁 Изменено
- Параметр `COLORED_LOGS` переименован в `ENABLE_COLORED_LOGS` и новым знчением по умолчанию теперь является `True` (было `False`). Это не ломающее изменение (так как изменилось значение по умолчанию), но теперь вы будете видеть предупреждение о неизвестном ключе в конфиге. Также, если вам не нужны цветные логи, вам нужно будет явно установить `False`.
- Попытка провести регистрацию после того, как она уже была проведена, теперь вызывает исключение `RuntimeError`, а не выводит предупреждение.

## Дорожная карта к v1.0
- Добавить подробную документацию (расширить docstrings, добавить re-docs / аналоге)
- Добавить автотесты
- Добавить поддержку регистрации сразу нескольких приложений (например `admin.py` в папке проекта, а не для конкретного приложения), для удобной работы с проектами с маленькими приложениями, чтобы не добавлять явный `admin.py` с созданием там `AdminRegistrar`
- Добавить резолвер классов по умолчанию с поддержкой спецификаторов вида "`Модель1 + Модель2`" (применить к моделям, наследующимся от Модель1 И от Модель2) вместо примитивного первого метча по MRO. Сейчас невозможно определить админ-класс по умолчанию для моделей со множественным наследованием (от базовых моделей или миксинов).
- Добавить "патч" админ-классы, или просто метод `AdminRegistrar.get_default_admin(type[Model]) -> type[ModelAdmin]` (в сочетании с `AdminRegistrar.set_for_model`), чтобы объединять админ-класс по умолчанию с админ-классом с определниями для конкретной модели. Сейчас нужно определять админ-класс явно и устанавливать его для конкретной модели.
- Возможно, добавить генерацию админ-классов: условный спецификатор `Model1Admin + Model2Admin` вместо ручного создания `Model12Admin`. Например, `SingletonAdmin + PagedModelAdmin` автоматически создаст админ-класс наследующийся от `SingletonAdmin` и `PagedModelAdmin` (`admin_class = type(..., (SingletonAdmin, PagedModelAdmin), ...)`) вместо явно созданного в проекте `class SingletonPagedAdmin(SingletonAdmin, PagedModelAdmin)`.
