import shutil
import tempfile

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from rest_framework import status
from rest_framework.test import APIClient, APITestCase

from conversations.models import Attachment, Message
from customers.models import Customer
from organizations.models import Organization, OrganizationMember
from tickets.models import Ticket

User = get_user_model()


def make_user(email, org=None, role=OrganizationMember.Role.AGENT, full_name=None):
    user = User.objects.create_user(
        email=email, full_name=full_name or email, password="Pass123!"
    )
    if org is not None:
        OrganizationMember.objects.create(user=user, organization=org, role=role)
    return user


class AttachmentTests(APITestCase):
    def setUp(self):
        self.media_dir = tempfile.mkdtemp(prefix="resolve-test-media-")
        self.override = override_settings(MEDIA_ROOT=self.media_dir)
        self.override.enable()
        self.addCleanup(self.override.disable)
        self.addCleanup(shutil.rmtree, self.media_dir, ignore_errors=True)

        self.client = APIClient()
        self.org = Organization.objects.create(name="Org A", slug="org-a")
        self.other_org = Organization.objects.create(name="Org B", slug="org-b")

        self.agent = make_user("agent@a.example", self.org, OrganizationMember.Role.AGENT, "Agent A")
        self.other_agent = make_user(
            "agent@b.example", self.other_org, OrganizationMember.Role.AGENT, "Agent B"
        )
        self.customer_user = make_user(
            "cust@a.example", self.org, OrganizationMember.Role.CUSTOMER, "Customer A"
        )
        self.customer = Customer.objects.create(
            organization=self.org,
            name="Customer A",
            email="cust@a.example",
            user=self.customer_user,
        )
        self.other_customer_user = make_user(
            "other@a.example", self.org, OrganizationMember.Role.CUSTOMER, "Other Customer"
        )
        self.other_customer = Customer.objects.create(
            organization=self.org,
            name="Other Customer",
            email="other@a.example",
            user=self.other_customer_user,
        )
        self.ticket = Ticket.objects.create(
            reference="T-ATT-1",
            subject="Attachment ticket",
            description="d",
            priority=Ticket.Priority.NORMAL,
            status=Ticket.Status.OPEN,
            customer=self.customer,
            organization=self.org,
            requested_by=self.agent,
        )
        self.other_ticket = Ticket.objects.create(
            reference="T-ATT-2",
            subject="Other ticket",
            description="d",
            priority=Ticket.Priority.NORMAL,
            status=Ticket.Status.OPEN,
            customer=self.other_customer,
            organization=self.org,
            requested_by=self.agent,
        )
        self.public_message = Message.objects.create(
            ticket=self.ticket,
            author=self.agent,
            body="Public reply",
            message_type=Message.Type.PUBLIC,
        )
        self.internal_message = Message.objects.create(
            ticket=self.ticket,
            author=self.agent,
            body="Internal note",
            message_type=Message.Type.INTERNAL,
        )
        self.other_public_message = Message.objects.create(
            ticket=self.other_ticket,
            author=self.agent,
            body="Other customer reply",
            message_type=Message.Type.PUBLIC,
        )

    def _upload(self, user, message, name="evidence.txt", content=b"hello", content_type="text/plain"):
        self.client.force_authenticate(user=user)
        upload = SimpleUploadedFile(name, content, content_type=content_type)
        return self.client.post(
            f"/api/conversations/messages/{message.id}/attachments/",
            {"file": upload},
            format="multipart",
        )

    def test_customer_can_upload_and_download_public_attachment_on_own_ticket(self):
        resp = self._upload(self.customer_user, self.public_message, content=b"hello attachment")
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED, resp.data)
        attachment = Attachment.objects.get(pk=resp.data["id"])
        self.assertTrue(attachment.file.name.startswith("attachments/ticket_"))
        self.assertTrue(attachment.file.storage.exists(attachment.file.name))

        # The API URL is the authenticated download route, not a media URL.
        self.assertEqual(
            resp.data["file_url"],
            f"http://testserver/api/conversations/attachments/{attachment.id}/download/",
        )
        self.assertNotIn("/media/", resp.data["file_url"])
        # The underlying storage URL/path is never exposed to clients.
        self.assertNotIn("file", resp.data)

        download = self.client.get(resp.data["file_url"])
        self.assertEqual(download.status_code, status.HTTP_200_OK)
        self.assertEqual(b"".join(download.streaming_content), b"hello attachment")
        self.assertIn("attachment", download["Content-Disposition"])
        self.assertEqual(download["X-Content-Type-Options"], "nosniff")

        # Message listing exposes only the authenticated download URL.
        listed = self.client.get(f"/api/tickets/{self.ticket.id}/messages/")
        self.assertEqual(listed.status_code, status.HTTP_200_OK)
        msg = next(m for m in listed.data["results"] if m["id"] == self.public_message.id)
        self.assertEqual(msg["attachments"][0]["file_url"], resp.data["file_url"])

    def test_customer_cannot_attach_to_internal_note(self):
        resp = self._upload(self.customer_user, self.internal_message)
        self.assertEqual(resp.status_code, status.HTTP_404_NOT_FOUND)
        self.assertFalse(Attachment.objects.exists())

    def test_customer_cannot_attach_to_another_customers_message(self):
        resp = self._upload(self.customer_user, self.other_public_message)
        self.assertEqual(resp.status_code, status.HTTP_404_NOT_FOUND)
        self.assertFalse(Attachment.objects.exists())

    def test_staff_can_attach_to_internal_note_but_customer_cannot_download_it(self):
        resp = self._upload(self.agent, self.internal_message, name="note.pdf", content=b"pdf")
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED, resp.data)
        url = resp.data["file_url"]

        self.client.force_authenticate(user=self.customer_user)
        self.assertEqual(
            self.client.get(url).status_code, status.HTTP_404_NOT_FOUND
        )

        self.client.force_authenticate(user=self.agent)
        download = self.client.get(url)
        self.assertEqual(download.status_code, status.HTTP_200_OK)
        self.assertEqual(b"".join(download.streaming_content), b"pdf")

    def test_download_requires_authentication(self):
        resp = self._upload(self.agent, self.public_message)
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.client.force_authenticate(user=None)
        self.assertEqual(
            self.client.get(resp.data["file_url"]).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_other_organization_staff_cannot_upload_download_or_delete(self):
        self.client.force_authenticate(user=self.customer_user)
        created = self._upload(self.customer_user, self.public_message)
        attachment_id = created.data["id"]
        url = created.data["file_url"]

        self.client.force_authenticate(user=self.other_agent)
        self.assertEqual(
            self._upload(self.other_agent, self.public_message).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            self.client.get(url).status_code, status.HTTP_404_NOT_FOUND
        )
        self.assertEqual(
            self.client.delete(f"/api/conversations/attachments/{attachment_id}/").status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_upload_validation_rejects_bad_extension_empty_and_oversized_files(self):
        resp = self._upload(self.agent, self.public_message, name="malware.exe", content=b"x")
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

        resp = self._upload(self.agent, self.public_message, name="empty.txt", content=b"")
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

        with override_settings(ATTACHMENT_MAX_SIZE_BYTES=5):
            resp = self._upload(
                self.agent, self.public_message, name="big.txt", content=b"123456"
            )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("too large", resp.data["detail"].lower())

        self.client.force_authenticate(user=self.agent)
        resp = self.client.post(
            f"/api/conversations/messages/{self.public_message.id}/attachments/",
            {},
            format="multipart",
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(Attachment.objects.exists())

    def test_upload_sanitizes_path_traversal_filename(self):
        resp = self._upload(
            self.agent, self.public_message, name="../../outside.txt", content=b"safe"
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED, resp.data)
        attachment = Attachment.objects.get(pk=resp.data["id"])
        self.assertEqual(attachment.filename, "outside.txt")
        self.assertNotIn("..", attachment.file.name)
        self.assertTrue(attachment.file.name.startswith("attachments/ticket_"))

    def test_delete_only_allowed_for_uploader_or_platform_admin(self):
        created = self._upload(self.customer_user, self.public_message)
        attachment_id = created.data["id"]
        attachment = Attachment.objects.get(pk=attachment_id)
        stored_name = attachment.file.name

        # Another customer in the same org cannot see/delete it.
        self.client.force_authenticate(user=self.other_customer_user)
        self.assertEqual(
            self.client.delete(f"/api/conversations/attachments/{attachment_id}/").status_code,
            status.HTTP_404_NOT_FOUND,
        )

        # Staff in the same org can see it but cannot delete someone else's upload.
        self.client.force_authenticate(user=self.agent)
        self.assertEqual(
            self.client.delete(f"/api/conversations/attachments/{attachment_id}/").status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Uploader can delete; the stored file is removed too.
        self.client.force_authenticate(user=self.customer_user)
        resp = self.client.delete(f"/api/conversations/attachments/{attachment_id}/")
        self.assertEqual(resp.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Attachment.objects.filter(pk=attachment_id).exists())
        self.assertFalse(attachment.file.storage.exists(stored_name))

    def test_media_directory_is_not_publicly_routed(self):
        self.client.force_authenticate(user=self.agent)
        resp = self._upload(self.agent, self.public_message)
        attachment = Attachment.objects.get(pk=resp.data["id"])
        self.client.force_authenticate(user=None)
        self.assertEqual(
            self.client.get(f"/media/{attachment.file.name}").status_code,
            status.HTTP_404_NOT_FOUND,
        )
