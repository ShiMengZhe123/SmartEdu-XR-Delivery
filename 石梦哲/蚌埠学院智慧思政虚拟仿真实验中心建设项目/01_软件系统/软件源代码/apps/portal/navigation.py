from .services import public_category_tree


def public_navigation(request):
    """Expose only published category branches to public templates."""
    return {"public_nav_tree": public_category_tree()}
