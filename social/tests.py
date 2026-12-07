from io import BytesIO
from datetime import timedelta
import tempfile

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from .forms import PostForm, RegistrationForm
from .models import Comment, Follow, Like, Post, Profile, validate_image

User = get_user_model()


def valid_png():
    image = Image.new('RGB', (2, 2), color='purple')
    output = BytesIO()
    image.save(output, format='PNG')
    return SimpleUploadedFile('test.png', output.getvalue(), content_type='image/png')


class TemporaryMediaMixin:
    def setUp(self):
        super().setUp()
        self.temporary_media = tempfile.TemporaryDirectory()
        self.media_settings = override_settings(
            DEBUG=True,
            MEDIA_ROOT=self.temporary_media.name,
            ROOT_URLCONF='social.test_urls',
        )
        self.media_settings.enable()

    def tearDown(self):
        self.media_settings.disable()
        self.temporary_media.cleanup()
        for profile in Profile.objects.exclude(image=''):
            profile.image.delete(save=False)
        for post in Post.objects.exclude(image=''):
            post.image.delete(save=False)
        super().tearDown()


class AuthenticationTests(TemporaryMediaMixin, TestCase):
    def test_registration_creates_account_and_profile_and_logs_user_in(self):
        response = self.client.post(
            reverse('register'),
            {
                'username': 'newmember',
                'email': 'new@example.com',
                'password1': 'Safe-password-123!',
                'password2': 'Safe-password-123!',
            },
        )
        self.assertRedirects(response, reverse('feed'))
        user = User.objects.get(username='newmember')
        self.assertEqual(user.email, 'new@example.com')
        self.assertTrue(user.profile)
        self.assertEqual(self.client.session['_auth_user_id'], str(user.pk))

    def test_registration_requires_valid_password_and_unique_email(self):
        User.objects.create_user('existing', email='taken@example.com', password='Safe-password-123!')
        form = RegistrationForm(
            data={
                'username': 'another',
                'email': 'TAKEN@example.com',
                'password1': 'short',
                'password2': 'short',
            }
        )
        self.assertFalse(form.is_valid())
        self.assertIn('email', form.errors)
        self.assertIn('password2', form.errors)

    def test_login_and_post_only_logout(self):
        User.objects.create_user('member', password='Safe-password-123!')
        response = self.client.post(
            reverse('login'),
            {'username': 'member', 'password': 'Safe-password-123!'},
        )
        self.assertRedirects(response, reverse('feed'))
        self.assertEqual(self.client.get(reverse('logout')).status_code, 405)
        response = self.client.post(reverse('logout'))
        self.assertRedirects(response, reverse('feed'))
        self.assertNotIn('_auth_user_id', self.client.session)


class ProfileTests(TemporaryMediaMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.owner = User.objects.create_user('owner', email='owner@example.com', password='Safe-password-123!')
        self.other = User.objects.create_user('other', password='Safe-password-123!')

    def test_user_can_edit_own_profile_and_upload_picture(self):
        self.client.force_login(self.owner)
        response = self.client.post(
            reverse('edit_profile'),
            {
                'username': 'owner',
                'email': 'owner@example.com',
                'first_name': 'First',
                'last_name': 'Last',
                'bio': 'Hello, community.',
                'image': valid_png(),
            },
        )
        self.assertRedirects(response, reverse('profile', args=['owner']))
        self.owner.profile.refresh_from_db()
        self.assertEqual(self.owner.profile.bio, 'Hello, community.')
        self.assertTrue(self.owner.profile.image.name.startswith('profiles/'))
        self.assertTrue(self.owner.profile.image.storage.exists(self.owner.profile.image.name))
        media_response = self.client.get(self.owner.profile.image.url)
        self.assertEqual(
            media_response.status_code,
            200,
            f'{self.owner.profile.image.url}: {media_response.wsgi_request.resolver_match}',
        )
        media_response.close()

    def test_profile_edit_requires_login_and_other_profiles_are_not_editable(self):
        response = self.client.get(reverse('edit_profile'))
        self.assertRedirects(response, f"{reverse('login')}?next={reverse('edit_profile')}")
        self.client.force_login(self.other)
        response = self.client.post(
            reverse('edit_profile'),
            {
                'username': 'other',
                'email': 'other@example.com',
                'first_name': '',
                'last_name': '',
                'bio': 'Attempted edit',
            },
        )
        self.assertRedirects(response, reverse('profile', args=['other']))
        self.owner.profile.refresh_from_db()
        self.assertEqual(self.owner.profile.bio, '')
        self.assertEqual(self.owner.username, 'owner')
        self.other.profile.refresh_from_db()
        self.assertEqual(self.other.profile.bio, 'Attempted edit')

    def test_invalid_profile_image_is_rejected(self):
        self.client.force_login(self.owner)
        response = self.client.post(
            reverse('edit_profile'),
            {
                'username': 'owner',
                'email': 'owner@example.com',
                'first_name': '',
                'last_name': '',
                'bio': 'No fake image',
                'image': SimpleUploadedFile('fake.png', b'not an image', content_type='image/png'),
            },
        )
        self.assertEqual(response.status_code, 200)
        self.owner.profile.refresh_from_db()
        self.assertEqual(self.owner.profile.bio, '')


class PostTests(TemporaryMediaMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.author = User.objects.create_user('author', password='Safe-password-123!')
        self.other = User.objects.create_user('visitor', password='Safe-password-123!')
        self.post = Post.objects.create(author=self.author, content='Original post')

    def test_post_creation_requires_login_and_accepts_text_or_image(self):
        response = self.client.post(reverse('create_post'), {'content': 'Not signed in'})
        self.assertEqual(response.status_code, 302)
        self.client.force_login(self.author)
        response = self.client.post(reverse('create_post'), {'content': 'New update'})
        self.assertRedirects(response, reverse('feed'))
        self.assertTrue(Post.objects.filter(author=self.author, content='New update').exists())
        response = self.client.post(reverse('create_post'), {'content': '', 'image': valid_png()})
        self.assertRedirects(response, reverse('feed'))
        self.assertTrue(Post.objects.filter(author=self.author, content='').exists())
        self.assertFalse(PostForm(data={'content': '  '}).is_valid())

    def test_only_author_can_edit_and_delete_posts(self):
        self.client.force_login(self.other)
        self.assertEqual(
            self.client.get(reverse('edit_post', args=[self.post.pk])).status_code,
            404,
        )
        self.assertEqual(
            self.client.post(reverse('delete_post', args=[self.post.pk])).status_code,
            404,
        )
        self.assertTrue(Post.objects.filter(pk=self.post.pk).exists())
        self.assertNotContains(
            self.client.get(reverse('profile', args=['author'])),
            reverse('delete_post', args=[self.post.pk]),
        )

        self.client.force_login(self.author)
        self.assertContains(
            self.client.get(reverse('profile', args=['author'])),
            reverse('delete_post', args=[self.post.pk]),
        )
        response = self.client.post(
            reverse('edit_post', args=[self.post.pk]),
            {'content': 'Updated post'},
        )
        self.assertRedirects(response, reverse('profile', args=['author']))
        self.post.refresh_from_db()
        self.assertEqual(self.post.content, 'Updated post')
        response = self.client.post(reverse('delete_post', args=[self.post.pk]), follow=True)
        self.assertRedirects(response, reverse('profile', args=['author']))
        self.assertContains(response, 'Your post has been deleted.')
        self.assertFalse(Post.objects.filter(pk=self.post.pk).exists())

    def test_post_delete_returns_404_for_missing_or_malformed_ids(self):
        self.client.force_login(self.author)
        self.assertEqual(
            self.client.post(reverse('delete_post', args=[self.post.pk + 1000])).status_code,
            404,
        )
        self.assertEqual(self.client.post('/posts/not-an-id/delete/').status_code, 404)
        self.assertTrue(Post.objects.filter(pk=self.post.pk).exists())

    def test_post_delete_rejects_get_requests(self):
        self.client.force_login(self.author)
        self.assertEqual(self.client.get(reverse('delete_post', args=[self.post.pk])).status_code, 405)
        self.assertTrue(Post.objects.filter(pk=self.post.pk).exists())

    def test_post_delete_requires_csrf(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.author)
        response = client.post(reverse('delete_post', args=[self.post.pk]))
        self.assertEqual(response.status_code, 403)
        self.assertTrue(Post.objects.filter(pk=self.post.pk).exists())

    def test_post_image_rejects_files_over_size_limit(self):
        oversized = SimpleUploadedFile('large.png', b'x' * (5 * 1024 * 1024 + 1))
        with self.assertRaises(ValidationError):
            validate_image(oversized)

    def test_feed_shows_newest_posts_first_and_static_css_is_available(self):
        later = Post.objects.create(author=self.author, content='Later')
        Post.objects.filter(pk=self.post.pk).update(created_at=timezone.now() - timedelta(days=1))
        self.post.refresh_from_db()
        response = self.client.get(reverse('feed'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual([post.pk for post in response.context['posts']], [later.pk, self.post.pk])
        from django.contrib.staticfiles.finders import find
        self.assertIsNotNone(find('social/css/styles.css'))


class InteractionTests(TemporaryMediaMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.author = User.objects.create_user('author', password='Safe-password-123!')
        self.member = User.objects.create_user('member', password='Safe-password-123!')
        self.third = User.objects.create_user('third', password='Safe-password-123!')
        self.post = Post.objects.create(author=self.author, content='Conversation starter')

    def test_like_toggles_without_duplicate_rows(self):
        self.assertEqual(
            self.client.post(reverse('toggle_like', args=[self.post.pk])).status_code,
            302,
        )
        self.assertFalse(Like.objects.filter(user=self.member, post=self.post).exists())
        self.client.force_login(self.member)
        self.client.post(reverse('toggle_like', args=[self.post.pk]))
        self.assertEqual(Like.objects.filter(user=self.member, post=self.post).count(), 1)
        self.client.post(reverse('toggle_like', args=[self.post.pk]))
        self.assertEqual(Like.objects.filter(user=self.member, post=self.post).count(), 0)

    def test_database_rejects_duplicate_likes(self):
        Like.objects.create(user=self.member, post=self.post)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Like.objects.create(user=self.member, post=self.post)

    def test_database_rejects_duplicate_follows(self):
        Follow.objects.create(follower=self.member, following=self.author)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Follow.objects.create(follower=self.member, following=self.author)

    def test_comments_can_be_created_and_deleted_only_by_their_author(self):
        self.client.force_login(self.member)
        response = self.client.post(
            reverse('add_comment', args=[self.post.pk]),
            {'content': 'A thoughtful comment'},
        )
        self.assertRedirects(response, reverse('feed'))
        comment = Comment.objects.get(post=self.post)
        self.assertContains(
            self.client.get(reverse('feed')),
            reverse('delete_comment', args=[comment.pk]),
        )
        self.client.force_login(self.third)
        self.assertEqual(self.client.post(reverse('delete_comment', args=[comment.pk])).status_code, 404)
        self.assertTrue(Comment.objects.filter(pk=comment.pk).exists())
        self.assertNotContains(
            self.client.get(reverse('feed')),
            reverse('delete_comment', args=[comment.pk]),
        )
        self.client.force_login(self.member)
        self.assertEqual(self.client.get(reverse('delete_comment', args=[comment.pk])).status_code, 405)
        response = self.client.post(reverse('delete_comment', args=[comment.pk]), follow=True)
        self.assertRedirects(response, reverse('feed'))
        self.assertContains(response, 'Your comment has been deleted.')
        self.assertFalse(Comment.objects.filter(pk=comment.pk).exists())
        self.assertEqual(self.client.post(reverse('delete_comment', args=[comment.pk])).status_code, 404)
        self.assertEqual(self.client.post('/comments/not-an-id/delete/').status_code, 404)

    def test_comment_delete_requires_csrf(self):
        comment = Comment.objects.create(
            post=self.post,
            author=self.member,
            content='Keep this comment.',
        )
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.member)
        response = client.post(reverse('delete_comment', args=[comment.pk]))
        self.assertEqual(response.status_code, 403)
        self.assertTrue(Comment.objects.filter(pk=comment.pk).exists())

    def test_follow_counts_toggle_and_lists(self):
        self.client.force_login(self.member)
        profile_url = reverse('profile', args=['author'])
        self.client.post(reverse('toggle_follow', args=['author']))
        self.assertEqual(Follow.objects.filter(follower=self.member, following=self.author).count(), 1)
        response = self.client.get(profile_url)
        self.assertEqual(response.context['follower_count'], 1)
        self.assertEqual(response.context['following_count'], 0)
        self.assertContains(self.client.get(reverse('follow_list', args=['author', 'followers'])), 'member')
        self.client.post(reverse('toggle_follow', args=['author']))
        self.assertFalse(Follow.objects.filter(follower=self.member, following=self.author).exists())

    def test_self_follow_is_rejected_by_view_and_database(self):
        self.client.force_login(self.member)
        self.client.post(reverse('toggle_follow', args=['member']))
        self.assertFalse(Follow.objects.filter(follower=self.member, following=self.member).exists())
        with self.assertRaises(IntegrityError), transaction.atomic():
            Follow.objects.create(follower=self.member, following=self.member)

    def test_follow_and_comment_actions_require_login(self):
        follow_response = self.client.post(reverse('toggle_follow', args=['author']))
        comment_response = self.client.post(
            reverse('add_comment', args=[self.post.pk]),
            {'content': 'Anonymous comment'},
        )
        self.assertEqual(follow_response.status_code, 302)
        self.assertEqual(comment_response.status_code, 302)
        self.assertFalse(Follow.objects.exists())
        self.assertFalse(Comment.objects.exists())

    def test_like_and_comment_forms_reject_get_mutations_and_external_redirects(self):
        self.client.force_login(self.member)
        response = self.client.get(reverse('toggle_like', args=[self.post.pk]))
        self.assertEqual(response.status_code, 405)
        response = self.client.post(
            reverse('toggle_like', args=[self.post.pk]),
            {'next': 'https://example.com'},
        )
        self.assertRedirects(response, reverse('feed'))
        self.client.post(reverse('add_comment', args=[self.post.pk]), {'content': ''})
        self.assertFalse(Comment.objects.exists())
