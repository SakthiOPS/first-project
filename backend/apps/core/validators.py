"""Shared input rules.

* Phone numbers: exactly 10 digits, nothing else (no +91, spaces, dashes, letters, extensions).
* Person names: letters, spaces and . ' - only (no digits).
* Images: at most 2 MB and a real image file."""
import re

from rest_framework import serializers

MAX_IMAGE_BYTES = 2 * 1024 * 1024
PHONE_RE = re.compile(r"^\d{10}$")
ALLOWED_NAME_PUNCT = " .'-"


def validate_phone10(value, *, required: bool = False):
    """Returns the 10-digit string, or None for an empty optional value."""
    value = (value or "").strip()
    if not value:
        if required:
            raise serializers.ValidationError("Enter a 10-digit mobile number.")
        return None
    if not PHONE_RE.match(value):
        raise serializers.ValidationError("Enter exactly 10 digits (numbers only, no +91, spaces or letters).")
    return value


def validate_person_name(value, *, required: bool = True):
    value = " ".join((value or "").split())
    if not value:
        if required:
            raise serializers.ValidationError("This field is required.")
        return ""
    if not all(ch.isalpha() or ch in ALLOWED_NAME_PUNCT for ch in value):
        raise serializers.ValidationError("Use letters only - numbers and symbols are not allowed in names.")
    return value


def validate_image_upload(image):
    if image is None:
        return image
    if image.size > MAX_IMAGE_BYTES:
        raise serializers.ValidationError("Image must be 2 MB or smaller.")
    content_type = getattr(image, "content_type", "") or ""
    if content_type and not content_type.startswith("image/"):
        raise serializers.ValidationError("Upload an image file (JPG, PNG, WEBP or GIF).")
    return image
