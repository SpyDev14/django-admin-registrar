from typing import Sequence

from django.core.checks import ERROR, register, Tags, CheckMessage, WARNING

from admin_registrar.internal.reflection import typename
from admin_registrar import conf, registrars


class Codes:
	UNKNOWN_CONFIG_KEYS_WARNING = "W001"
	SPECIFIED_CVAR_VALUE_INVALID = "E001"
	DEFER_DOES_NOT_WORK_FOR_THIS_APP = "E002"

for name, value in ((attr, getattr(Codes, attr)) for attr in dir(Codes)):
	if not isinstance(value, str): continue
	if name.startswith('_'): continue
	if not name.isupper(): continue

	setattr(Codes, name, f"admin_registrar.{value}")


@register(Tags.admin)
def check_unknown_config_keys(*args, **kwargs) -> Sequence[CheckMessage]:
	config_dict = conf._get_config_dict()
	messages: list[CheckMessage] = []

	known_keys = conf.Config._get_cvar_names()
	for unknown_key in config_dict.keys() - known_keys:
		messages.append(CheckMessage(
			WARNING, f"Unknown admin_registrar config key: \"{unknown_key}\"",
			id=Codes.UNKNOWN_CONFIG_KEYS_WARNING
		))

	if messages:
		messages[-1].hint = f"Maybe it's deprecated or typo? Known keys: {', '.join(known_keys)}."

	return messages

@register(Tags.admin)
def check_all_specified_cvars_valid(*args, **kwargs) -> Sequence[CheckMessage]:
	messages = []
	for cvar_attr in conf.Config._get_cvar_names():
		try: getattr(conf.config, cvar_attr)
		except (conf.CVarTypeError, conf.CVarValueError) as ex:
			messages.append(CheckMessage(
				ERROR, f"{typename(ex)}: {ex}",
				id=Codes.SPECIFIED_CVAR_VALUE_INVALID
			))
	return messages

@register(Tags.admin)
def check_deffered_registration(*args, **kwargs) -> Sequence[CheckMessage]:
	messages: list[CheckMessage] = []
	for app in registrars._get_apps_with_deffered_registration_where_ready_was_not_called():
		messages.append(CheckMessage(
			ERROR, f"AdminRegistrar for {app} uses deffer registration, but "
			f"{typename(app)}.ready was not called.",
			id=Codes.DEFER_DOES_NOT_WORK_FOR_THIS_APP
		))

	if messages:
		messages[-1].hint = (
			f"Check 'django.contrib.admin' is previous at {app.name}, or "
			f"override {typename(app)}.ready explicit and call "
			" AdminRegistrar.register in there (defer registration by manual)."
		)

	return messages
