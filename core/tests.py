import io
from PIL import Image
from django.test import TestCase, Client, override_settings
from django.urls import reverse
from django.core.files.uploadedfile import SimpleUploadedFile
from django.contrib.auth.hashers import make_password
from django.utils import timezone
from core.models import User, Event, EventMember, Photo, Gallery


@override_settings(STORAGES={
    "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
})
class PhotoSharingTestCase(TestCase):

    def setUp(self):
        self.client = Client()

        # 1. Create Admin User
        self.admin_user = User.objects.create_user(
            username="admin@trizen.com",
            email="admin@trizen.com",
            password="AdminPass123!",
            name="Admin Lead",
            role=User.Role.ADMIN,
        )

        # 2. Create Team Member A (Assigned)
        self.team_user_a = User.objects.create_user(
            username="team_a@trizen.com",
            email="team_a@trizen.com",
            password="TeamPass123!",
            name="Team Member A",
            role=User.Role.TEAM_MEMBER,
        )

        # 3. Create Team Member B (Unassigned)
        self.team_user_b = User.objects.create_user(
            username="team_b@trizen.com",
            email="team_b@trizen.com",
            password="TeamPass123!",
            name="Team Member B",
            role=User.Role.TEAM_MEMBER,
        )

        # 4. Create Event and assign Team Member A
        self.event = Event.objects.create(
            title="Vijay and Rashmika's Wedding",
            description="Wedding ceremony photos",
            created_by=self.admin_user,
        )
        EventMember.objects.create(event=self.event, user=self.admin_user)
        EventMember.objects.create(event=self.event, user=self.team_user_a)

        # 5. Create Sample Image for tests
        img = Image.new("RGB", (800, 600), color="blue")
        img_bytes = io.BytesIO()
        img.save(img_bytes, format="JPEG")
        self.sample_image = SimpleUploadedFile(
            "sample.jpg", img_bytes.getvalue(), content_type="image/jpeg"
        )

        # 6. Create Published Gallery with PIN 123456
        self.gallery = Gallery.objects.create(
            event=self.event,
            slug="vijays-wedding",
            pin_hash=make_password("123456"),
            title="Vijay and Rashmika's Wedding",
            is_published=True,
            published_at=timezone.now(),
        )

        # 7. Upload Sample Photo
        img_bytes.seek(0)
        self.photo = Photo.objects.create(
            event=self.event,
            uploaded_by=self.team_user_a,
            image=SimpleUploadedFile("test_photo.jpg", img_bytes.getvalue(), content_type="image/jpeg"),
            filename="test_photo.jpg",
            storage_location=f"events/{self.event.id}/photos/",
            file_size=len(img_bytes.getvalue()),
            mime_type="image/jpeg",
            width=800,
            height=600,
            is_selected=True,
        )

    # 1. Authentication Test
    def test_admin_and_team_member_login(self):
        # Login Admin
        login_res_admin = self.client.login(username="admin@trizen.com", password="AdminPass123!")
        self.assertTrue(login_res_admin)

        # Login Team Member
        self.client.logout()
        login_res_team = self.client.login(username="team_a@trizen.com", password="TeamPass123!")
        self.assertTrue(login_res_team)

    # 2. Event Isolation Test
    def test_team_member_event_isolation(self):
        # Team Member A (Assigned) accesses event -> 200 OK
        self.client.login(username="team_a@trizen.com", password="TeamPass123!")
        res_a = self.client.get(reverse("event_detail", kwargs={"pk": self.event.pk}))
        self.assertEqual(res_a.status_code, 200)

        # Team Member B (Unassigned) accesses event -> 403 Forbidden
        self.client.logout()
        self.client.login(username="team_b@trizen.com", password="TeamPass123!")
        res_b = self.client.get(reverse("event_detail", kwargs={"pk": self.event.pk}))
        self.assertEqual(res_b.status_code, 403)

    # 3. Gallery Publishing Authorization Test
    def test_team_member_cannot_publish_gallery(self):
        self.client.login(username="team_a@trizen.com", password="TeamPass123!")
        res = self.client.post(
            reverse("gallery_publish", kwargs={"pk": self.event.pk}),
            {"title": "Hacked Gallery", "pin": "999999", "is_published": "on"}
        )
        self.assertEqual(res.status_code, 403)

    # 4. Photo Upload & Pillow Processing Test
    def test_photo_upload_processing_and_thumbnail(self):
        self.client.login(username="team_a@trizen.com", password="TeamPass123!")
        
        img = Image.new("RGB", (1000, 750), color="red")
        img_bytes = io.BytesIO()
        img.save(img_bytes, format="JPEG")
        upload_file = SimpleUploadedFile("upload_test.jpg", img_bytes.getvalue(), content_type="image/jpeg")

        res = self.client.post(
            reverse("api_photo_upload", kwargs={"event_id": self.event.pk}),
            {"photos": upload_file},
            format="multipart"
        )
        self.assertEqual(res.status_code, 201)

        new_photo = Photo.objects.filter(filename="upload_test.jpg").first()
        self.assertIsNotNone(new_photo)
        self.assertEqual(new_photo.width, 1000)
        self.assertEqual(new_photo.height, 750)
        self.assertIsNotNone(new_photo.thumbnail)

    # 5. PIN Protection Locked State Test
    def test_gallery_pin_protection_locked_state(self):
        # Access public gallery without PIN verification
        res = self.client.get(reverse("public_gallery", kwargs={"slug": self.gallery.slug}))
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "Enter the 6-digit access PIN")

    # 6. PIN Verification Wrong PIN Test
    def test_gallery_pin_verification_wrong_pin(self):
        res = self.client.post(
            reverse("api_gallery_verify_pin", kwargs={"slug": self.gallery.slug}),
            {"pin": "000000"},
            content_type="application/json"
        )
        self.assertEqual(res.status_code, 401)
        self.assertFalse(res.json().get("success"))

    # 7. PIN Verification Correct PIN Test
    def test_gallery_pin_verification_correct_pin(self):
        # Submit correct PIN 123456
        res_verify = self.client.post(
            reverse("api_gallery_verify_pin", kwargs={"slug": self.gallery.slug}),
            {"pin": "123456"},
            content_type="application/json"
        )
        self.assertEqual(res_verify.status_code, 200)
        self.assertTrue(res_verify.json().get("success"))

        # Subsequent GET to gallery renders unlocked photos
        res_unlocked = self.client.get(reverse("public_gallery", kwargs={"slug": self.gallery.slug}))
        self.assertEqual(res_unlocked.status_code, 200)
        self.assertContains(res_unlocked, "test_photo.jpg")

    # 8. Unpublished Gallery Access Test
    def test_unpublished_gallery_returns_404(self):
        self.gallery.is_published = False
        self.gallery.save()

        # Unauthenticated customer accessing unpublished gallery -> 404
        res = self.client.get(reverse("public_gallery", kwargs={"slug": self.gallery.slug}))
        self.assertEqual(res.status_code, 404)

    # 9. Private Direct Access Security Test (Bypass Prevention)
    def test_private_photo_access_cannot_be_bypassed(self):
        # Direct unauthenticated access to private media serve endpoint -> 403 Forbidden
        url = reverse("private_media_serve", kwargs={"photo_id": self.photo.id, "photo_type": "original"})
        res_unauth = self.client.get(url)
        self.assertEqual(res_unauth.status_code, 403)

        # Authenticated assigned team member access -> 200 OK or 302 Redirect to R2 location
        self.client.login(username="team_a@trizen.com", password="TeamPass123!")
        res_auth = self.client.get(url)
        self.assertIn(res_auth.status_code, [200, 302])

    # 10. Photo Deletion Authorization Test (Admin Only)
    def test_admin_can_delete_photo_and_team_member_forbidden(self):
        url = reverse("api_photo_delete", kwargs={"event_id": self.event.id})

        # Team Member attempting to delete photo -> 403 Forbidden
        self.client.login(username="team_a@trizen.com", password="TeamPass123!")
        res_forbidden = self.client.post(url, {"photo_ids": [str(self.photo.id)]}, content_type="application/json")
        self.assertEqual(res_forbidden.status_code, 403)
        self.assertTrue(Photo.objects.filter(id=self.photo.id).exists())

        # Admin attempting to delete photo -> 200 OK and photo removed
        self.client.logout()
        self.client.login(username="admin@trizen.com", password="AdminPass123!")
        res_success = self.client.post(url, {"photo_ids": [str(self.photo.id)]}, content_type="application/json")
        self.assertEqual(res_success.status_code, 200)
        self.assertFalse(Photo.objects.filter(id=self.photo.id).exists())

    # 11. Superuser Crew Dashboard RBAC & Lifecycle Test
    def test_superuser_crew_management_console_and_permissions(self):
        superuser = User.objects.create_superuser(
            username="super@trizen.com",
            email="super@trizen.com",
            password="SuperPass123!",
            name="Studio Director",
        )
        crew_url = reverse("crew_dashboard")

        # Team member & non-superuser Admin are forbidden -> 403
        self.client.login(username="team_a@trizen.com", password="TeamPass123!")
        self.assertEqual(self.client.get(crew_url).status_code, 403)
        self.client.logout()

        self.client.login(username="admin@trizen.com", password="AdminPass123!")
        self.assertEqual(self.client.get(crew_url).status_code, 403)
        self.client.logout()

        # Superuser can load Crew Console and create new pre-provisioned crew account
        self.client.login(username="super@trizen.com", password="SuperPass123!")
        res_get = self.client.get(crew_url)
        self.assertEqual(res_get.status_code, 200)
        self.assertContains(res_get, "Studio Crew")

        res_create = self.client.post(crew_url, {
            "name": "Meera Nair",
            "email": "meera@trizen.com",
            "role": User.Role.TEAM_MEMBER,
            "password": "CrewPass123!",
            "password_confirm": "CrewPass123!",
        })
        self.assertEqual(res_create.status_code, 302)
        new_crew = User.objects.get(email="meera@trizen.com")
        self.assertEqual(new_crew.role, User.Role.TEAM_MEMBER)
        self.assertTrue(new_crew.is_active)

        # Toggle role to ADMIN
        res_role = self.client.post(
            reverse("crew_update_role", kwargs={"pk": new_crew.id}),
            {"role": User.Role.ADMIN},
        )
        self.assertEqual(res_role.status_code, 302)
        new_crew.refresh_from_db()
        self.assertEqual(new_crew.role, User.Role.ADMIN)

        # Reset password and verify new login works
        res_pw = self.client.post(
            reverse("crew_reset_password", kwargs={"pk": new_crew.id}),
            {"new_password": "ResetPass999!", "confirm_password": "ResetPass999!"},
        )
        self.assertEqual(res_pw.status_code, 302)
        self.client.logout()
        self.assertTrue(self.client.login(username="meera@trizen.com", password="ResetPass999!"))

        # Suspend crew member as superuser (cannot self-suspend)
        self.client.logout()
        self.client.login(username="super@trizen.com", password="SuperPass123!")
        self.client.post(reverse("crew_toggle_active", kwargs={"pk": superuser.id}))
        superuser.refresh_from_db()
        self.assertTrue(superuser.is_active)

        self.client.post(reverse("crew_toggle_active", kwargs={"pk": new_crew.id}))
        new_crew.refresh_from_db()
        self.assertFalse(new_crew.is_active)
        self.client.logout()
        self.assertFalse(self.client.login(username="meera@trizen.com", password="ResetPass999!"))

        # Non-superuser cannot call crew_delete -> 403
        self.client.login(username="team_a@trizen.com", password="TeamPass123!")
        self.assertEqual(
            self.client.post(reverse("crew_delete", kwargs={"pk": new_crew.id})).status_code,
            403,
        )
        self.client.logout()

        # Superuser cannot delete self, can permanently delete crew account
        self.client.login(username="super@trizen.com", password="SuperPass123!")
        self.client.post(reverse("crew_delete", kwargs={"pk": superuser.id}))
        self.assertTrue(User.objects.filter(id=superuser.id).exists())

        res_del = self.client.post(reverse("crew_delete", kwargs={"pk": new_crew.id}))
        self.assertRedirects(res_del, crew_url)
        self.assertFalse(User.objects.filter(id=new_crew.id).exists())

    # 12. Superuser Login Tab, Bulk Photo Delete, and Full Event Delete Test
    def test_superuser_login_portal_bulk_photo_delete_and_event_delete(self):
        User.objects.create_superuser(
            username="director@trizen.com",
            email="director@trizen.com",
            password="DirectorPass123!",
            name="Studio Director",
        )
        login_url = reverse("login")

        # Non-superuser attempting Superuser Login portal is rejected cleanly
        res_non_super = self.client.post(login_url, {
            "email": "admin@trizen.com",
            "password": "AdminPass123!",
            "portal": "superuser",
        })
        self.assertEqual(res_non_super.status_code, 200)
        self.assertContains(res_non_super, "does not have Superuser privileges")

        # Superuser logging in via Superuser Login portal redirects to /crew/
        res_super = self.client.post(login_url, {
            "email": "director@trizen.com",
            "password": "DirectorPass123!",
            "portal": "superuser",
        })
        self.assertRedirects(res_super, reverse("crew_dashboard"))

        # Bulk photo delete via API removes multiple photos at once
        photo2 = Photo.objects.create(
            event=self.event,
            uploaded_by=self.admin_user,
            image=SimpleUploadedFile("bulk2.jpg", b"abc", content_type="image/jpeg"),
            filename="bulk2.jpg",
            storage_location="test/bulk2.jpg",
            file_size=3,
            mime_type="image/jpeg",
        )
        del_url = reverse("api_photo_delete", kwargs={"event_id": self.event.id})
        res_bulk = self.client.post(
            del_url,
            {"photo_ids": [str(self.photo.id), str(photo2.id)]},
            content_type="application/json",
        )
        self.assertEqual(res_bulk.status_code, 200)
        self.assertEqual(res_bulk.json()["deleted_count"], 2)
        self.assertEqual(self.event.photos.count(), 0)

        # Team Member cannot delete entire event -> 403
        ev_del_url = reverse("event_delete", kwargs={"pk": self.event.id})
        self.client.logout()
        self.client.login(username="team_a@trizen.com", password="TeamPass123!")
        self.assertEqual(self.client.post(ev_del_url).status_code, 403)
        self.assertTrue(Event.objects.filter(id=self.event.id).exists())

        # Admin can delete entire event -> redirects to dashboard & cascades
        self.client.logout()
        self.client.login(username="admin@trizen.com", password="AdminPass123!")
        res_ev_del = self.client.post(ev_del_url)
        self.assertRedirects(res_ev_del, reverse("dashboard"))
        self.assertFalse(Event.objects.filter(id=self.event.id).exists())
