"""
View functions for the Listings application.

Provides the following endpoints:
- create: Create a new listing, then redirect to my_listings (awaiting admin review).
- payment: Mock payment page that transitions listing status from pending_payment to active.
- list: Browse active listings with gender segregation, MCDM filtering, and city/type filters.
- detail: Display listing details, compatibility analysis, and join request status.
- my_listings: Display all listings owned by the current user across all statuses.

Listing lifecycle (review before payment):
  Create -> pending_review -> admin approves -> pending_payment -> pay -> active

Access control rules:
- Hosts and property owners are redirected to my_listings instead of the browse page.
- Only seekers have access to the listing browse page.
"""

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.views.decorators.http import require_POST
from django.http import JsonResponse
from django.db.models import Avg
from .models import Listing, Review, Favorite
from .forms import ListingForm, ListingFilterForm, ReviewForm
from match_engine.services import calculate_compatibility
from join_requests.models import JoinRequest


@login_required
def create_listing_view(request):
    """
    Handle creation of a new housing listing.

    Business rules:
    - Seekers are not permitted to create listings.
    - A resident_host can only have ONE non-terminal listing at a time
      (terminal = closed or rejected). Property owners can have multiple.
    - A newly created listing starts with 'pending_review' status (awaiting admin approval).
    - Upon successful creation, the user is redirected to my_listings page.
    """
    if request.user.role == 'seeker':
        messages.error(request, 'الباحثون لا يمكنهم إضافة إعلانات.')
        return redirect('listings:list')

    # Enforce single active listing for resident_host
    # A resident_host logically has one room to share; only one non-terminal listing allowed
    if request.user.role == 'resident_host':
        terminal_statuses = ('closed', 'rejected')
        has_active_listing = Listing.objects.filter(
            owner=request.user
        ).exclude(
            status__in=terminal_statuses
        ).exists()
        if has_active_listing:
            messages.warning(
                request,
                'لديك إعلان نشط بالفعل. يمكنك إنشاء إعلان جديد بعد إغلاق الإعلان الحالي.'
            )
            return redirect('listings:my_listings')

    if request.method == 'POST':
        form = ListingForm(request.POST, request.FILES, user=request.user)
        if form.is_valid():
            listing = form.save(commit=False)
            listing.owner = request.user
            # Status defaults to 'pending_review' as defined in the model
            listing.save()
            messages.info(request, 'تم إنشاء إعلانك بنجاح! سيتم مراجعته من قبل الإدارة.')
            return redirect('listings:my_listings')
    else:
        form = ListingForm(user=request.user)

    return render(request, 'listings/create.html', {'form': form})


@login_required
def payment_view(request, pk):
    """
    Mock payment page for simulating the listing fee payment process.

    Lifecycle (review-first flow):
    1. Admin approves the listing -> status transitions to 'pending_payment'.
    2. The user confirms payment on this page.
    3. The status transitions directly to 'active' (listing goes live).

    Business rules:
    - Only the listing owner can process the payment.
    - Duplicate payments are prevented; the listing must be in 'pending_payment' status.
    """
    listing = get_object_or_404(Listing, pk=pk, owner=request.user)

    # Verify the listing is awaiting payment
    if listing.status != 'pending_payment':
        messages.warning(request, 'هذا الإعلان ليس بانتظار الدفع.')
        return redirect('listings:my_listings')

    if request.method == 'POST':
        # Payment confirmed - activate the listing directly
        listing.status = 'active'
        listing.save()
        messages.success(
            request,
            'تم الدفع بنجاح! إعلانك الآن نشط ومتاح للباحثين.'
        )
        return redirect('listings:my_listings')

    return render(request, 'listings/payment.html', {'listing': listing})


@login_required
def listing_list_view(request):
    """
    Browse active listings (restricted to seekers).

    Business rules:
    - Hosts and property owners are automatically redirected to "my listings."
    - Only listings with 'active' status are displayed.
    - Gender segregation: users see only listings matching their gender.
    - The user's own listings are excluded.
    - MCDM-SAW filtering: roommate_needed listings below 50% compatibility are hidden from seekers.
    - Additional filters: city and listing type.
    """
    # Hosts and property owners cannot browse - redirect to my listings
    if request.user.role in ('resident_host', 'property_owner'):
        return redirect('listings:my_listings')

    # Verify gatekeeper requirement for seekers
    if request.user.is_gatekeeper_required and not request.user.is_questionnaire_completed:
        return redirect('profiles:questionnaire')

    # Retrieve active listings only, enforcing gender segregation
    listings = Listing.objects.filter(
        status='active',
        gender_restriction=request.user.gender,
    ).exclude(
        owner=request.user
    ).order_by('-created_at')

    # --- Filter by city and listing type ---
    filter_form = ListingFilterForm(request.GET)
    if filter_form.is_valid():
        city = filter_form.cleaned_data.get('city')
        listing_type = filter_form.cleaned_data.get('listing_type')
        if city:
            listings = listings.filter(city=city)
        if listing_type:
            listings = listings.filter(listing_type=listing_type)

    # MCDM-SAW compatibility filtering for seekers
    final_listings = []
    for listing in listings:
        if listing.listing_type == 'roommate_needed' and request.user.role == 'seeker':
            try:
                seeker_q = request.user.questionnaire
                host_q = listing.owner.questionnaire
                match_data = calculate_compatibility(seeker_q, host_q)

                # Rule: minimum 50% compatibility threshold
                if match_data['total_match_percentage'] >= 50:
                    listing.match_percentage = match_data['total_match_percentage']
                    listing.match_details = match_data['details']
                    final_listings.append(listing)
            except Exception:
                # If no questionnaire exists, safely skip this listing
                pass
        else:
            # Full unit or non-seeker user -> MCDM filter does not apply
            final_listings.append(listing)

    # Sort by compatibility percentage in descending order
    final_listings.sort(
        key=lambda x: getattr(x, 'match_percentage', 0), reverse=True
    )

    # Annotate favorite status for current user
    favorited_ids = set()
    if request.user.is_authenticated:
        favorited_ids = set(
            Favorite.objects.filter(
                user=request.user,
                listing__in=[l.pk for l in final_listings],
            ).values_list('listing_id', flat=True)
        )
    for listing in final_listings:
        listing.is_favorited = listing.pk in favorited_ids

    return render(request, 'listings/list.html', {
        'listings': final_listings,
        'filter_form': filter_form,
    })


@login_required
def listing_detail_view(request, pk):
    """
    Display the detail page for a specific listing.

    Business rules:
    - Only active or full listings are viewable by non-owners.
    - Gender segregation: users cannot view listings of the opposite gender.
    - Compatibility analysis is computed and displayed for seekers only.
    - If the seeker has a pending join request, its status is shown instead of the apply button.
    """
    listing = get_object_or_404(Listing, pk=pk)

    # Allow the listing owner to view their listing regardless of status
    if listing.owner != request.user:
        # Non-owners can only view active or full listings
        if listing.status not in ('active', 'full'):
            messages.error(request, 'هذا الإعلان غير متاح حالياً.')
            return redirect('listings:list')

        # Enforce gender segregation
        if listing.gender_restriction != request.user.gender:
            messages.error(request, 'غير مصرح لك بمشاهدة هذا الإعلان.')
            return redirect('listings:list')

    # Compute compatibility score (for seekers viewing roommate listings only)
    match_data = None
    roommate_matches = []
    if listing.listing_type == 'roommate_needed' and request.user.role == 'seeker':
        try:
            seeker_q = request.user.questionnaire
            host_q = listing.owner.questionnaire
            match_data = calculate_compatibility(seeker_q, host_q)
        except Exception:
            pass

        # Compute compatibility with each accepted roommate in this listing
        accepted_requests = JoinRequest.objects.filter(
            listing=listing, status='accepted'
        ).select_related('seeker')

        for jr in accepted_requests:
            # Skip computing compatibility with the current user themselves
            if jr.seeker == request.user:
                continue
            try:
                roommate_q = jr.seeker.questionnaire
                seeker_q = request.user.questionnaire
                rm_match = calculate_compatibility(seeker_q, roommate_q)
                roommate_matches.append({
                    'user': jr.seeker,
                    'match_data': rm_match,
                })
            except Exception:
                pass

    # Retrieve the existing join request (if any) to display status instead of the apply button
    existing_request = None
    if request.user.role == 'seeker' and listing.owner != request.user:
        existing_request = JoinRequest.objects.filter(
            seeker=request.user, listing=listing
        ).first()

    # Load approved reviews and compute average rating
    reviews = listing.reviews.filter(is_approved=True).select_related('reviewer')
    avg_rating = reviews.aggregate(avg=Avg('rating'))['avg']
    review_count = reviews.count()

    # Check if current user has already reviewed this listing
    user_review = None
    review_form = None
    if request.user.is_authenticated and request.user != listing.owner:
        user_review = Review.objects.filter(
            reviewer=request.user, listing=listing
        ).first()
        if not user_review:
            review_form = ReviewForm()

    # Check if current user has favorited this listing
    is_favorited = False
    if request.user.is_authenticated:
        is_favorited = Favorite.objects.filter(
            user=request.user, listing=listing
        ).exists()

    return render(request, 'listings/detail.html', {
        'listing': listing,
        'match_data': match_data,
        'roommate_matches': roommate_matches,
        'existing_request': existing_request,
        'reviews': reviews,
        'avg_rating': avg_rating,
        'review_count': review_count,
        'user_review': user_review,
        'review_form': review_form,
        'is_favorited': is_favorited,
    })


@login_required
def my_listings_view(request):
    """
    Display all listings owned by the current user, grouped by lifecycle status.

    Listings are organized into sections: active, full, pending_review,
    pending_payment, rejected, and closed. Seekers are redirected away
    since they do not own listings.
    """
    if request.user.role == 'seeker':
        messages.error(request, 'الباحثون لا يملكون إعلانات.')
        return redirect('listings:list')

    all_listings = Listing.objects.filter(owner=request.user).order_by('-created_at')

    # Annotate each listing with its join request count for delete button visibility
    for listing in all_listings:
        listing.has_requests = listing.requests.exists()

    # Group listings by status for organized display
    grouped = {
        'active': [],
        'full': [],
        'pending_review': [],
        'pending_payment': [],
        'rejected': [],
        'closed': [],
    }
    for listing in all_listings:
        if listing.status in grouped:
            grouped[listing.status].append(listing)

    return render(request, 'listings/my_listings.html', {
        'listings': all_listings,
        'grouped': grouped,
    })


@login_required
@require_POST
def delete_listing_view(request, pk):
    """
    Delete a listing owned by the current user. POST only.

    Business rules:
    - Only the listing owner can delete their listing.
    - A listing can ONLY be deleted if it has exactly 0 join requests.
    - If any join requests exist (any status), deletion is blocked.
    """
    listing = get_object_or_404(Listing, pk=pk, owner=request.user)

    # Check if ANY join requests exist for this listing (regardless of status)
    if listing.requests.exists():
        messages.error(
            request,
            'لا يمكن حذف هذا الإعلان لأنه يحتوي على طلبات انضمام.'
        )
        return redirect('listings:my_listings')

    listing.delete()
    messages.success(request, 'تم حذف الإعلان بنجاح.')
    return redirect('listings:my_listings')


@login_required
@require_POST
def submit_review_view(request, pk):
    """
    Submit a review/rating for a listing. POST only.

    Business rules:
    - Users cannot review their own listings.
    - Each user can only submit one review per listing (unique_together enforced).
    - Reviews auto-publish immediately (is_approved=True by default).
    """
    listing = get_object_or_404(Listing, pk=pk)

    # Prevent listing owners from reviewing their own listing
    if listing.owner == request.user:
        messages.error(request, 'لا يمكنك تقييم إعلانك الخاص.')
        return redirect('listings:detail', pk=pk)

    # Prevent duplicate reviews
    if Review.objects.filter(reviewer=request.user, listing=listing).exists():
        messages.warning(request, 'لقد قمت بتقييم هذا الإعلان مسبقاً.')
        return redirect('listings:detail', pk=pk)

    form = ReviewForm(request.POST)
    if form.is_valid():
        review = form.save(commit=False)
        review.reviewer = request.user
        review.listing = listing
        review.save()
        messages.success(request, 'تم إضافة تقييمك بنجاح!')
    else:
        messages.error(request, 'حدث خطأ في التقييم. يرجى المحاولة مرة أخرى.')

    return redirect('listings:detail', pk=pk)


@login_required
@require_POST
def toggle_favorite_view(request, pk):
    """
    AJAX endpoint to toggle a listing as favorite/unfavorite.

    Returns JSON with the new favorite state for seamless UI updates.
    """
    listing = get_object_or_404(Listing, pk=pk)
    favorite, created = Favorite.objects.get_or_create(
        user=request.user, listing=listing
    )
    if not created:
        # Already favorited -> remove it
        favorite.delete()
        return JsonResponse({'is_favorited': False})
    return JsonResponse({'is_favorited': True})


@login_required
def my_favorites_view(request):
    """
    Display the user's favorited/bookmarked listings.

    Shows all favorited listings with favorite timestamps.
    """
    favorites = Favorite.objects.filter(
        user=request.user,
    ).select_related('listing', 'listing__owner').order_by('-created_at')

    # Annotate each listing for template consistency
    listings = []
    for fav in favorites:
        fav.listing.is_favorited = True
        listings.append(fav.listing)

    return render(request, 'listings/favorites.html', {
        'listings': listings,
    })
