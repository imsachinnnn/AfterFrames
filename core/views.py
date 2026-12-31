import os
import random
import mimetypes
from django.conf import settings
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.hashers import make_password
from django.db.models import Count
from django.http import HttpResponse, Http404, HttpResponseForbidden
from django.utils import timezone
from django.utils.text import slugify
from django.contrib import messages
from django.views.decorators.http import require_POST

from .models import User, Event, EventMember, Photo, Gallery
from .forms import LoginForm, EventForm, GalleryForm, CrewCreateForm
from .permissions import is_admin_user, is_assigned_to_event, admin_required, superuser_required
from .utils import get_signed_media_url, delete_photo_storage_files


def login_view(request):
    if request.user.is_authenticated:
        if request.user.is_superuser and request.GET.get('portal') == 'superuser':
            return redirect('crew_dashboard')
        return redirect('dashboard')

    next_url = request.GET.get('next', '') or request.POST.get('next', '')
    default_portal = 'superuser' if ('/crew' in next_url or request.GET.get('portal') == 'superuser') else 'studio'
    selected_portal = request.POST.get('portal', default_portal)

    if request.method == 'POST':
        form = LoginForm(request.POST)
        if form.is_valid():
            user = form.cleaned_data['user']
            if selected_portal == 'superuser' and not user.is_superuser:
                form.add_error(None, "This account does not have Superuser privileges.")
            else:
                login(request, user)
                messages.success(request, f"Welcome back, {user.name or user.email}!")
                if selected_portal == 'superuser':
                    return redirect('crew_dashboard')
                if next_url and next_url.startswith('/') and not next_url.startswith('//'):
                    return redirect(next_url)
                return redirect('dashboard')
    else:
        form = LoginForm()
    return render(request, 'auth/login.html', {
        'form': form,
        'selected_portal': selected_portal,
        'next_url': next_url,
    })


def logout_view(request):
    logout(request)
    messages.info(request, "You have logged out.")
    return redirect('login')


STUDIO_GREETINGS = [
    ("Hi,", "{name}.", "Fresh rolls and quiet light await inside your archive."),
    ("Hello,", "{name}.", "Your photography studio is ready when you are."),
    ("Hey there,", "{name}.", "Step up to the light table and see what landed today."),
    ("Welcome back,", "{name}.", "Every collection is lined up cleanly for review."),
    ("Good to see you,", "{name}.", "Let’s curate today’s standout moments."),
    ("Hi {name},", "welcome in.", "Your events, crew uploads, and client galleries are live."),
    ("Hello {name},", "ready to frame?", "Pick the keepers and shape the next exhibition."),
    ("Step right in,", "{name}.", "Organise shoots, inspect contact sheets, and publish."),
    ("Great having you here,", "{name}.", "Let the photographs bring the emotion today."),
    ("Back in focus,", "{name}.", "Check what’s uploaded and ready for selection."),
    ("Hey {name},", "fresh rolls await.", "Browse recent shots and fine-tune your galleries."),
    ("Warm light today,", "{name}.", "Your studio archive is open and synchronised."),
    ("Hello again,", "{name}.", "Pick up right where your last curation session paused."),
    ("Hi {name},", "let’s make it sharp.", "Inspect full-resolution frames side by side."),
    ("Welcome to the archive,", "{name}.", "All assigned photographers and collections in one view."),
    ("Ready when you are,", "{name}.", "Curate collections and issue 6-digit client PINs."),
    ("Hey {name},", "what’s in the frame?", "Explore uploaded galleries and live client links."),
    ("Looking sharp today,", "{name}.", "Every detail on the contact sheet is queued up."),
    ("Hi {name},", "the studio is open.", "Coordinate crew rolls and gallery expiry windows."),
    ("Hello {name},", "step up to curate.", "Sort through new uploads and highlight the best plates."),
    ("Glad you stopped by,", "{name}.", "Review selected photographs and keep galleries moving."),
    ("Welcome to your desk,", "{name}.", "Clear counts, private R2 plates, and ready-to-share links."),
    ("Hey {name},", "time for the keepers.", "Open any studio event to inspect or upload frames."),
    ("Cheers to clean frames,", "{name}.", "Everything uploaded by your team is indexed below."),
    ("Hi {name},", "let photographs lead.", "Switch seamlessly between drafting and live exhibitions."),
    ("Back at the light table,", "{name}.", "Zero clutter—just your studio collections in order."),
    ("Hello {name},", "let’s frame today.", "Review crew assignments and exhibition availability."),
    ("Good energy today,", "{name}.", "Open an archive spread to preview high-res deliveries."),
    ("Hey there,", "welcome back, {name}.", "Check recent event counts and curate at your own pace."),
    ("Hiya,", "{name}.", "Another story begins inside your photography archive."),
]


def _build_greetings_for_user(user):
    raw_name = (user.name or user.email.split('@')[0]).strip()
    display_name = raw_name.split('(')[0].strip() or raw_name
    hour = timezone.localtime().hour
    if hour < 12:
        time_greeting = ("Good morning,", f"{display_name}.", "Early studio light—fresh rolls and collections are ready.")
    elif hour < 17:
        time_greeting = ("Good afternoon,", f"{display_name}.", "Afternoon studio check-in—your contact sheets await.")
    else:
        time_greeting = ("Good evening,", f"{display_name}.", "Quiet evening edit—review frames and curate galleries.")

    greetings = [
        {"lead": time_greeting[0], "accent": time_greeting[1], "subline": time_greeting[2]}
    ]
    for lead, accent, subline in STUDIO_GREETINGS:
        greetings.append({
            "lead": lead.format(name=display_name),
            "accent": accent.format(name=display_name),
            "subline": subline,
        })
    return greetings


@login_required
def dashboard_view(request):
    user = request.user
    if is_admin_user(user):
        events = Event.objects.all().order_by('-created_at')
    else:
        events = Event.objects.filter(assigned_members=user).order_by('-created_at')

    # Annotate events with photo metrics, crew, gallery status, and contact-sheet cover frames
    events_data = []
    hero_photo = None
    hero_plates = []
    total_photos_all = 0
    total_selected_all = 0
    published_count = 0

    for event in events:
        photos = event.photos.all()
        total_photos = photos.count()
        selected_photos = photos.filter(is_selected=True).count()
        total_photos_all += total_photos
        total_selected_all += selected_photos

        gallery = getattr(event, 'gallery', None)
        is_published = bool(gallery and gallery.is_published)
        is_expired = bool(gallery and gallery.is_expired())
        if is_published and not is_expired:
            published_count += 1

        preview_photos = photos.order_by('-is_selected', '-created_at')[:5]
        preview_frames = [
            {
                'thumb_url': get_signed_media_url(p, is_thumbnail=True, request=request),
                'original_url': get_signed_media_url(p, is_thumbnail=False, request=request),
                'filename': p.filename,
                'is_selected': p.is_selected,
                'width': p.width,
                'height': p.height,
            }
            for p in preview_photos
        ]
        if hero_photo is None and preview_frames:
            hero_photo = {
                'url': preview_frames[0]['original_url'],
                'filename': preview_frames[0]['filename'],
                'event_title': gallery.title if gallery else event.title,
                'event_pk': event.pk,
                'width': preview_frames[0]['width'],
                'height': preview_frames[0]['height'],
            }
        for frame in preview_frames:
            if len(hero_plates) < 4:
                hero_plates.append({
                    'url': frame['original_url'],
                    'thumb_url': frame['thumb_url'],
                    'filename': frame['filename'],
                    'event_title': gallery.title if gallery else event.title,
                    'event_url': f"/events/{event.pk}/",
                    'width': frame['width'],
                    'height': frame['height'],
                    'is_selected': frame['is_selected'],
                })
        events_data.append({
            'event': event,
            'total_photos': total_photos,
            'selected_photos': selected_photos,
            'gallery': gallery,
            'is_expired': is_expired,
            'assigned_members': list(event.assigned_members.all()),
            'cover_thumbs': [f['thumb_url'] for f in preview_frames[:3]],
            'preview_frames': preview_frames,
        })

    greetings_pool = _build_greetings_for_user(user)
    active_greeting = random.choice(greetings_pool)
    curation_ratio = round((total_selected_all / total_photos_all) * 100) if total_photos_all else 0

    return render(request, 'dashboard.html', {
        'events_data': events_data,
        'hero_photo': hero_photo,
        'hero_plates': hero_plates,
        'total_photos_all': total_photos_all,
        'total_selected_all': total_selected_all,
        'curation_ratio': curation_ratio,
        'published_count': published_count,
        'is_admin': is_admin_user(user),
        'active_greeting': active_greeting,
        'greetings_pool': greetings_pool,
    })


@login_required
@admin_required
def event_create_view(request):
    if request.method == 'POST':
        form = EventForm(request.POST)
        if form.is_valid():
            event = form.save(commit=False)
            event.created_by = request.user
            event.save()
            # Assign creator as an event member as well
            EventMember.objects.create(event=event, user=request.user)
            messages.success(request, f"Event '{event.title}' created successfully.")
            return redirect('event_detail', pk=event.pk)
    else:
        form = EventForm()
    return render(request, 'event_form.html', {'form': form})


@login_required
def event_detail_view(request, pk):
    event = get_object_or_404(Event, pk=pk)
    if not is_assigned_to_event(request.user, event):
        return HttpResponseForbidden("You are not assigned to this event.")

    is_admin = is_admin_user(request.user)
    photos = event.photos.all().select_related('uploaded_by').order_by('-created_at')
    gallery = getattr(event, 'gallery', None)
    
    # Process signed media URLs for each photo
    photos_data = []
    for photo in photos:
        photos_data.append({
            'photo': photo,
            'original_url': get_signed_media_url(photo, is_thumbnail=False, request=request),
            'thumb_url': get_signed_media_url(photo, is_thumbnail=True, request=request),
        })

    # Available team members to add (for Admin)
    available_users = []
    if is_admin:
        assigned_user_ids = event.assigned_members.values_list('id', flat=True)
        available_users = User.objects.exclude(id__in=assigned_user_ids)

    gallery_form = GalleryForm(instance=gallery) if is_admin else None

    return render(request, 'event_detail.html', {
        'event': event,
        'photos_data': photos_data,
        'total_photos': len(photos_data),
        'selected_photos': sum(1 for p in photos if p.is_selected),
        'gallery': gallery,
        'gallery_form': gallery_form,
        'is_admin': is_admin,
        'assigned_members': event.assigned_members.all(),
        'available_users': available_users,
    })


@login_required
@admin_required
def event_member_add_view(request, pk):
    event = get_object_or_404(Event, pk=pk)
    if request.method == 'POST':
        user_id = request.POST.get('user_id')
        if user_id:
            user_to_add = get_object_or_404(User, id=user_id)
            EventMember.objects.get_or_create(event=event, user=user_to_add)
            messages.success(request, f"Assigned {user_to_add.name or user_to_add.email} to event.")
        else:
            messages.error(request, "Please select a registered user to assign.")

    return redirect('event_detail', pk=pk)


@login_required
@admin_required
def event_member_remove_view(request, pk):
    event = get_object_or_404(Event, pk=pk)
    if request.method == 'POST':
        user_id = request.POST.get('user_id')
        if user_id:
            user_to_remove = get_object_or_404(User, id=user_id)
            # Cannot remove creator/owner
            if user_to_remove == event.created_by:
                messages.error(request, "Cannot remove the event creator.")
            else:
                EventMember.objects.filter(event=event, user=user_to_remove).delete()
                messages.success(request, f"Removed {user_to_remove.name or user_to_remove.email} from event.")
    return redirect('event_detail', pk=pk)


@login_required
@admin_required
@require_POST
def event_delete_view(request, pk):
    event = get_object_or_404(Event, pk=pk)
    event_title = event.title
    for photo in event.photos.all():
        delete_photo_storage_files(photo)
    event.delete()
    messages.success(request, f"Deleted event '{event_title}' and all associated photographs.")
    return redirect('dashboard')


@login_required
@admin_required
def gallery_publish_view(request, pk):
    event = get_object_or_404(Event, pk=pk)
    gallery = getattr(event, 'gallery', None)

    if request.method == 'POST':
        title = request.POST.get('title', '').strip() or event.title
        description = request.POST.get('description', '')
        pin = request.POST.get('pin', '').strip()
        is_published = request.POST.get('is_published') == 'on'

        # Validate 6-digit numeric PIN
        if pin:
            if len(pin) != 6 or not pin.isdigit():
                messages.error(request, "Access PIN must be exactly 6 numeric digits (e.g. 482917).")
                return redirect('event_detail', pk=pk)

        # Sync event title as well so Dashboard, Studio, and Gallery reflect the updated title
        event.title = title
        event.save()

        slug = slugify(title) or str(event.id)[:8]
        
        # Check slug collision
        if Gallery.objects.filter(slug=slug).exclude(event=event).exists():
            slug = f"{slug}-{str(event.id)[:4]}"

        expires_at_str = request.POST.get('expires_at', '').strip()
        expires_at = None
        if expires_at_str:
            try:
                expires_at = timezone.datetime.fromisoformat(expires_at_str)
            except Exception:
                pass

        if not gallery:
            if not pin:
                pin = "123456"  # Default 6-digit PIN if empty
            gallery = Gallery(
                event=event,
                title=title,
                description=description,
                slug=slug,
                pin_hash=make_password(pin),
                is_published=is_published,
                published_at=timezone.now() if is_published else None,
                expires_at=expires_at,
            )
        else:
            gallery.title = title
            gallery.description = description
            gallery.slug = slug
            gallery.expires_at = expires_at
            if pin:
                gallery.pin_hash = make_password(pin)
            if is_published and not gallery.is_published:
                gallery.published_at = timezone.now()
            gallery.is_published = is_published

        gallery.save()
        messages.success(request, f"Gallery configuration updated. PIN set to '{pin or 'existing'}'." if is_published else "Gallery saved as draft.")

    return redirect('event_detail', pk=pk)


def public_gallery_view(request, slug):
    gallery = get_object_or_404(Gallery, slug=slug)

    # If gallery is not published, return 404 for unauthenticated customers
    if not gallery.is_published and not is_admin_user(request.user):
        raise Http404("Gallery not found or is currently unpublished.")

    # Expiration check
    if gallery.is_expired() and not is_admin_user(request.user):
        return render(request, 'gallery.html', {
            'gallery': gallery,
            'is_expired': True,
        })

    session_key = f'gallery_unlocked_{slug}'
    is_unlocked = request.session.get(session_key, False) or is_admin_user(request.user)

    if not is_unlocked:
        return render(request, 'gallery.html', {
            'gallery': gallery,
            'is_locked': True,
        })

    # Render unlocked published gallery (Selected photos only)
    photos = gallery.event.photos.filter(is_selected=True).select_related('uploaded_by').order_by('-created_at')
    photos_data = []
    for photo in photos:
        photos_data.append({
            'photo': photo,
            'original_url': get_signed_media_url(photo, is_thumbnail=False, request=request),
            'thumb_url': get_signed_media_url(photo, is_thumbnail=True, request=request),
        })

    return render(request, 'gallery.html', {
        'gallery': gallery,
        'is_locked': False,
        'photos_data': photos_data,
        'total_photos': len(photos_data),
    })


def private_media_serve_view(request, photo_id, photo_type):
    """
    Direct Private Object Security Layer.
    Enforces that unauthenticated / unauthorized requests CANNOT access raw image files directly.
    """
    photo = get_object_or_404(Photo, id=photo_id)
    gallery = getattr(photo.event, 'gallery', None)
    
    # Permission Check
    authorized = False
    
    # 1. Admin or Assigned Team Member
    if request.user.is_authenticated and is_assigned_to_event(request.user, photo.event):
        authorized = True
    
    # 2. PIN-authenticated Customer accessing selected photo in a published, non-expired gallery
    elif gallery and gallery.is_published and not gallery.is_expired() and photo.is_selected:
        session_key = f'gallery_unlocked_{gallery.slug}'
        if request.session.get(session_key):
            authorized = True

    if not authorized:
        return HttpResponseForbidden("Unauthorized: Direct object access denied.")

    candidates = []
    if photo_type == 'thumb' and photo.thumbnail:
        candidates.append(photo.thumbnail)
    if photo.image:
        candidates.append(photo.image)

    for target_file in candidates:
        if getattr(settings, 'USE_R2_STORAGE', False):
            try:
                return redirect(target_file.url)
            except Exception:
                pass

        if target_file.name:
            local_path = os.path.join(settings.MEDIA_ROOT, target_file.name)
            if os.path.exists(local_path):
                content_type, _ = mimetypes.guess_type(local_path)
                if local_path.lower().endswith('.webp'):
                    content_type = 'image/webp'
                with open(local_path, 'rb') as f:
                    return HttpResponse(f.read(), content_type=content_type or 'image/jpeg')

        try:
            with target_file.open('rb') as f:
                content_type, _ = mimetypes.guess_type(target_file.name or '')
                if (target_file.name or '').lower().endswith('.webp'):
                    content_type = 'image/webp'
                return HttpResponse(f.read(), content_type=content_type or photo.mime_type or 'image/jpeg')
        except Exception:
            pass

    if photo.storage_location and photo.storage_location.startswith(('http://', 'https://')):
        return redirect(photo.storage_location)

    raise Http404("Photo binary file not found.")


@login_required
@superuser_required
def crew_dashboard_view(request):
    if request.method == 'POST':
        form = CrewCreateForm(request.POST)
        if form.is_valid():
            new_member = form.create_crew_user()
            messages.success(request, f"Pre-provisioned crew account created for {new_member.name or new_member.email} ({new_member.get_role_display()}).")
            return redirect('crew_dashboard')
    else:
        form = CrewCreateForm()

    crew_members = list(
        User.objects.annotate(
            assigned_count=Count('assigned_events', distinct=True),
            upload_count=Count('uploaded_photos', distinct=True),
        ).order_by('-is_superuser', '-is_active', 'role', 'name', 'email')
    )

    crew_total = len(crew_members)
    crew_active = sum(1 for m in crew_members if m.is_active)
    crew_inactive = crew_total - crew_active
    crew_admins = sum(1 for m in crew_members if m.is_admin())
    crew_photographers = crew_total - crew_admins

    return render(request, 'crew_dashboard.html', {
        'form': form,
        'crew_members': crew_members,
        'crew_total': crew_total,
        'crew_active': crew_active,
        'crew_inactive': crew_inactive,
        'crew_admins': crew_admins,
        'crew_photographers': crew_photographers,
    })


@login_required
@superuser_required
@require_POST
def crew_toggle_active_view(request, pk):
    target = get_object_or_404(User, pk=pk)
    if target == request.user:
        messages.error(request, "You cannot suspend your own superuser account.")
        return redirect('crew_dashboard')

    target.is_active = not target.is_active
    target.save(update_fields=['is_active', 'updated_at'])
    state_label = "reactivated" if target.is_active else "suspended"
    messages.success(request, f"Crew account for {target.name or target.email} has been {state_label}.")
    return redirect('crew_dashboard')


@login_required
@superuser_required
@require_POST
def crew_update_role_view(request, pk):
    target = get_object_or_404(User, pk=pk)
    new_role = request.POST.get('role', '').strip()
    if new_role not in (User.Role.ADMIN, User.Role.TEAM_MEMBER):
        messages.error(request, "Invalid studio role selected.")
        return redirect('crew_dashboard')

    if target.is_superuser and new_role != User.Role.ADMIN:
        messages.error(request, "Superuser accounts retain Admin / Lead authority.")
        return redirect('crew_dashboard')

    target.role = new_role
    target.save(update_fields=['role', 'updated_at'])
    messages.success(request, f"Updated role for {target.name or target.email} to {target.get_role_display()}.")
    return redirect('crew_dashboard')


@login_required
@superuser_required
@require_POST
def crew_reset_password_view(request, pk):
    target = get_object_or_404(User, pk=pk)
    new_password = request.POST.get('new_password', '')
    confirm_password = request.POST.get('confirm_password', '')

    if len(new_password) < 8:
        messages.error(request, "New password must be at least 8 characters long.")
        return redirect('crew_dashboard')
    if new_password != confirm_password:
        messages.error(request, "Password confirmation did not match.")
        return redirect('crew_dashboard')

    target.set_password(new_password)
    target.save(update_fields=['password', 'updated_at'])
    if target == request.user:
        update_session_auth_hash(request, target)
    messages.success(request, f"Updated studio password for {target.name or target.email}.")
    return redirect('crew_dashboard')


@login_required
@superuser_required
@require_POST
def crew_delete_view(request, pk):
    target = get_object_or_404(User, pk=pk)
    if target == request.user or target.is_superuser:
        messages.error(request, "Superuser accounts cannot be deleted from the Crew Console.")
        return redirect('crew_dashboard')

    seen_photo_ids = set()
    for photo in target.uploaded_photos.all():
        if photo.id not in seen_photo_ids:
            delete_photo_storage_files(photo)
            seen_photo_ids.add(photo.id)

    for ev in target.created_events.all():
        for photo in ev.photos.all():
            if photo.id not in seen_photo_ids:
                delete_photo_storage_files(photo)
                seen_photo_ids.add(photo.id)

    label = target.name or target.email
    target.delete()
    messages.success(request, f"Permanently deleted crew account for {label}.")
    return redirect('crew_dashboard')

