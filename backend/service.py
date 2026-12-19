from repository import Ad, PolicyRepository


def predict(ad: Ad, rules: PolicyRepository) -> bool:
    """True означает нарушение."""
    return ad.images_qty < rules.minimum_images(ad.is_verified_seller)
