from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied


def has_role(user, *, staff):
    return user.is_authenticated and user.is_active and user.is_staff == staff


def require_role(*, staff):
    def decorator(view):
        @login_required
        @wraps(view)
        def guarded(request, *args, **kwargs):
            if not has_role(request.user, staff=staff):
                raise PermissionDenied
            return view(request, *args, **kwargs)

        return guarded

    return decorator


customer_required = require_role(staff=False)
staff_required = require_role(staff=True)

