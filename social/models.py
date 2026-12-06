from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator
from django.db import models
from django.utils import timezone
from PIL import Image, UnidentifiedImageError


MAX_IMAGE_SIZE = 5 * 1024 * 1024
ALLOWED_IMAGE_FORMATS = {'JPEG', 'PNG', 'GIF', 'WEBP'}


def validate_image(image):
    if image.size > MAX_IMAGE_SIZE:
        raise ValidationError('Images must be 5 MB or smaller.')
    try:
        image_file = Image.open(image)
        if image_file.format not in ALLOWED_IMAGE_FORMATS:
            raise ValidationError('Upload a JPEG, PNG, GIF, or WEBP image.')
        if image_file.width * image_file.height > 25_000_000:
            raise ValidationError('Image dimensions must be 25 megapixels or smaller.')
        image_file.verify()
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError) as error:
        raise ValidationError('Upload a valid image file.') from error
    finally:
        image.seek(0)


class Profile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='profile',
    )
    image = models.ImageField(
        upload_to='profiles/',
        blank=True,
        validators=[FileExtensionValidator(['jpg', 'jpeg', 'png', 'gif', 'webp']), validate_image],
    )
    bio = models.TextField(max_length=500, blank=True)
    joined_at = models.DateTimeField(default=timezone.now)

    def __str__(self):
        return f'{self.user.username} profile'


class Post(models.Model):
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='posts',
    )
    content = models.TextField(max_length=2000, blank=True)
    image = models.ImageField(
        upload_to='posts/',
        blank=True,
        validators=[FileExtensionValidator(['jpg', 'jpeg', 'png', 'gif', 'webp']), validate_image],
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def clean(self):
        super().clean()
        if not (self.content or '').strip() and not self.image:
            raise ValidationError('A post needs text or an image.')

    def __str__(self):
        return f'Post by {self.author.username} at {self.created_at:%Y-%m-%d %H:%M}'


class Like(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='likes',
    )
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name='likes')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['user', 'post'], name='unique_user_post_like'),
        ]

    def __str__(self):
        return f'{self.user.username} likes post {self.post_id}'


class Comment(models.Model):
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name='comments')
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='comments',
    )
    content = models.CharField(max_length=500)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return f'Comment by {self.author.username} on post {self.post_id}'


class Follow(models.Model):
    follower = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='following_relationships',
    )
    following = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='follower_relationships',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['follower', 'following'],
                name='unique_follower_following',
            ),
            models.CheckConstraint(
                condition=~models.Q(follower=models.F('following')),
                name='prevent_self_follow',
            ),
        ]

    def clean(self):
        super().clean()
        if self.follower_id and self.follower_id == self.following_id:
            raise ValidationError('You cannot follow yourself.')

    def __str__(self):
        return f'{self.follower.username} follows {self.following.username}'
