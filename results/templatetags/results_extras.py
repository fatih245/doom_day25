from django import template

register = template.Library()


@register.filter
def has_group(user, group_name):
    if not user.is_authenticated:
        return False
    if user.is_superuser:
        return True
    return user.groups.filter(name=group_name).exists()


@register.filter
def station_code(station):
    if not station:
        return ''
    return f'{station.polling_center.code}-{station.number:02d}'


@register.filter
def get_item(mapping, key):
    if not mapping:
        return None
    return mapping.get(key)
