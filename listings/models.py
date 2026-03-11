"""
Listing and Review models for the SakanMatch housing platform.

Implements the listing lifecycle state machine:
  pending_review -> pending_payment -> active -> full -> closed
  pending_review -> rejected (admin rejects)

Business rules:
- gender_restriction is automatically derived from the owner's gender.
- When accepted_count >= capacity, the listing transitions to 'full'.
- Seekers can only view listings with 'active' status.
- Admin reviews listings before payment is required.
"""

from django.db import models
from django.conf import settings
from django.core.validators import MinValueValidator, MaxValueValidator
from django.utils.translation import gettext_lazy as _
from profiles.models import SAUDI_CITY_CHOICES


class Listing(models.Model):
    """
    Represents a housing listing within the SakanMatch platform.

    Attributes:
        owner: The user who created the listing (ForeignKey).
        listing_type: Type of listing (roommate needed / full unit).
        status: Current state within the listing lifecycle.
        capacity: Required number of occupants.
        accepted_count: Number of currently accepted applicants.
        gender_restriction: Allowed gender, automatically set from the owner's profile.
    """

    # --- Listing type, status, and gender choices ---
    LISTING_TYPE_CHOICES = (
        ('roommate_needed', _('مطلوب شريك سكن (غرفة/سرير)')),
        ('full_unit', _('وحدة سكنية كاملة')),
    )

    STATUS_CHOICES = (
        ('pending_review', _('بانتظار مراجعة الإدارة')),
        ('pending_payment', _('بانتظار الدفع')),
        ('active', _('نشط ومفعل')),
        ('full', _('مكتمل السعة')),
        ('closed', _('مغلق')),
        ('rejected', _('مرفوض من الإدارة')),
    )

    GENDER_CHOICES = (
        ('male', _('ذكر')),
        ('female', _('أنثى')),
    )

    # --- Model fields ---
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='listings',
        verbose_name=_('صاحب الإعلان'),
    )
    listing_type = models.CharField(
        _('نوع الإعلان'), max_length=20, choices=LISTING_TYPE_CHOICES
    )

    title = models.CharField(_('عنوان الإعلان'), max_length=200)
    description = models.TextField(_('تفاصيل الإعلان'))
    location = models.CharField(_('الموقع / الحي'), max_length=255)
    city = models.CharField(
        _('المدينة'),
        max_length=20,
        choices=SAUDI_CITY_CHOICES,
        blank=True,
        default='',
    )

    price = models.DecimalField(
        _('السعر (شهرياً)'), max_digits=10, decimal_places=2
    )
    capacity = models.PositiveIntegerField(
        _('عدد الأشخاص المطلوبين (السعة)'), default=1
    )
    accepted_count = models.PositiveIntegerField(
        _('عدد المقبولين حالياً'), default=0
    )

    # Listing status - tracks the full lifecycle
    status = models.CharField(
        _('حالة الإعلان'),
        max_length=20,
        choices=STATUS_CHOICES,
        default='pending_review',
    )

    gender_restriction = models.CharField(
        _('مخصص لـ'), max_length=10, choices=GENDER_CHOICES, blank=True
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    rooms = models.PositiveIntegerField(
        _('عدد الغرف'), default=1,
        help_text=_('عدد الغرف في الوحدة السكنية.'),
    )
    area = models.PositiveIntegerField(
        _('المساحة (متر مربع)'), default=50,
        help_text=_('المساحة الإجمالية بالمتر المربع.'),
    )

    image = models.ImageField(
        _('صورة الإعلان'),
        upload_to='listings/',
        blank=True,
        null=True,
        help_text=_('صورة توضيحية للعقار أو الغرفة (اختياري).'),
    )

    class Meta:
        ordering = ['-created_at']
        verbose_name = _('إعلان')
        verbose_name_plural = _('الإعلانات')

    # --- Computed properties (backward compatibility) ---
    @property
    def is_active(self):
        """Return True if the listing status is 'active'. Provided for backward compatibility."""
        return self.status == 'active'

    @property
    def is_full(self):
        """Return True if the listing has reached full capacity. Provided for backward compatibility."""
        return self.status == 'full'

    def save(self, *args, **kwargs):
        """
        Override save to enforce automatic business rules:
        1. Set gender_restriction from the owner's gender if not already set.
        2. Transition status to 'full' when accepted_count >= capacity (only if currently active).
        """
        # Automatically assign gender restriction from the owner
        if not self.gender_restriction and self.owner_id:
            self.gender_restriction = self.owner.gender

        # Check capacity fulfillment only when the listing is active
        if self.status == 'active' and self.accepted_count >= self.capacity:
            self.status = 'full'

        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.title} - {self.get_listing_type_display()}"


class Review(models.Model):
    """
    Represents a user review/rating for a housing listing.

    Reviews auto-publish immediately (is_approved defaults to True).
    The is_approved boolean exists for future admin moderation capabilities.

    Attributes:
        reviewer: The user who submitted the review.
        listing: The listing being reviewed.
        rating: Star rating from 1 to 5.
        comment: Optional text comment.
        is_approved: Boolean flag for future admin moderation (default True).
        created_at: Timestamp of review submission.
    """

    reviewer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='reviews',
        verbose_name=_('المُقيّم'),
    )
    listing = models.ForeignKey(
        Listing,
        on_delete=models.CASCADE,
        related_name='reviews',
        verbose_name=_('الإعلان'),
    )
    rating = models.PositiveIntegerField(
        _('التقييم'),
        validators=[MinValueValidator(1), MaxValueValidator(5)],
        help_text=_('تقييم من 1 إلى 5 نجوم.'),
    )
    comment = models.TextField(
        _('التعليق'), blank=True, default='',
        help_text=_('تعليق اختياري حول تجربتك.'),
    )
    is_approved = models.BooleanField(
        _('معتمد'), default=True,
        help_text=_('يُنشر تلقائياً. يمكن للإدارة إخفاؤه لاحقاً.'),
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        unique_together = ('reviewer', 'listing')
        verbose_name = _('تقييم')
        verbose_name_plural = _('التقييمات')

    def __str__(self):
        return f"تقييم {self.reviewer.username} - {self.listing.title} ({self.rating}/5)"


class Favorite(models.Model):
    """
    Represents a user's bookmarked/favorited listing.

    Allows seekers to save listings for later viewing.
    unique_together prevents duplicate favorites.

    Attributes:
        user: The user who favorited the listing.
        listing: The favorited listing.
        created_at: Timestamp of when the listing was favorited.
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='favorites',
        verbose_name=_('المستخدم'),
    )
    listing = models.ForeignKey(
        Listing,
        on_delete=models.CASCADE,
        related_name='favorites',
        verbose_name=_('الإعلان'),
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('user', 'listing')
        ordering = ['-created_at']
        verbose_name = _('مفضلة')
        verbose_name_plural = _('المفضلات')

    def __str__(self):
        return f"{self.user.username} - {self.listing.title}"
