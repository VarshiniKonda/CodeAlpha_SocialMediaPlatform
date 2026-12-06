from django.contrib import messages
from django.contrib.auth import get_user_model, login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView, LogoutView
from django.db.models import BooleanField, Count, Exists, OuterRef, Value
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .forms import (
    CommentForm,
    PostForm,
    ProfileForm,
    ProfileUserForm,
    RegistrationForm,
)
from .models import Comment, Follow, Like, Post, Profile

User = get_user_model()


class SocialLoginView(LoginView):
    template_name = 'social/login.html'
    redirect_authenticated_user = True


class SocialLogoutView(LogoutView):
    http_method_names = ['post', 'options']


def register(request):
    if request.user.is_authenticated:
        return redirect('feed')
    form = RegistrationForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, 'Welcome! Your account is ready.')
        return redirect('feed')
    return render(request, 'social/register.html', {'form': form})


def feed(request):
    posts = Post.objects.select_related('author', 'author__profile').annotate(
        like_count=Count('likes', distinct=True),
        comment_count=Count('comments', distinct=True),
    ).order_by('-created_at', '-pk')
    if request.user.is_authenticated:
        posts = posts.annotate(
            liked_by_user=Exists(Like.objects.filter(post=OuterRef('pk'), user=request.user))
        )
    else:
        posts = posts.annotate(liked_by_user=Value(False, output_field=BooleanField()))
    return render(request, 'social/feed.html', {'posts': posts, 'comment_form': CommentForm()})


def profile(request, username):
    profile_user = get_object_or_404(User, username=username)
    user_profile, _ = Profile.objects.get_or_create(user=profile_user)
    posts = profile_user.posts.select_related('author', 'author__profile').annotate(
        like_count=Count('likes', distinct=True),
        comment_count=Count('comments', distinct=True),
        liked_by_user=Exists(
            Like.objects.filter(post=OuterRef('pk'), user=request.user)
        ) if request.user.is_authenticated else Value(False, output_field=BooleanField()),
    ).order_by('-created_at', '-pk')
    is_following = (
        request.user.is_authenticated
        and Follow.objects.filter(follower=request.user, following=profile_user).exists()
    )
    return render(
        request,
        'social/profile.html',
        {
            'profile_user': profile_user,
            'profile': user_profile,
            'posts': posts,
            'follower_count': profile_user.follower_relationships.count(),
            'following_count': profile_user.following_relationships.count(),
            'is_following': is_following,
            'comment_form': CommentForm(),
        },
    )


@login_required
def edit_profile(request):
    user_profile, _ = Profile.objects.get_or_create(user=request.user)
    user_form = ProfileUserForm(request.POST or None, instance=request.user)
    profile_form = ProfileForm(request.POST or None, request.FILES or None, instance=user_profile)
    if request.method == 'POST':
        user_valid = user_form.is_valid()
        profile_valid = profile_form.is_valid()
        if user_valid and profile_valid:
            user_form.save()
            profile_form.save()
            messages.success(request, 'Your profile has been updated.')
            return redirect('profile', username=request.user.username)
    return render(
        request,
        'social/edit_profile.html',
        {'user_form': user_form, 'profile_form': profile_form},
    )


@login_required
def create_post(request):
    form = PostForm(request.POST or None, request.FILES or None)
    if request.method == 'POST' and form.is_valid():
        post = form.save(commit=False)
        post.author = request.user
        post.save()
        messages.success(request, 'Your post is live.')
        return redirect('feed')
    return render(request, 'social/post_form.html', {'form': form, 'title': 'Create a post'})


@login_required
def edit_post(request, post_id):
    post = get_object_or_404(Post, pk=post_id, author=request.user)
    form = PostForm(request.POST or None, request.FILES or None, instance=post)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Your post has been updated.')
        return redirect('profile', username=request.user.username)
    return render(request, 'social/post_form.html', {'form': form, 'title': 'Edit post'})


@login_required
@require_POST
def delete_post(request, post_id):
    post = get_object_or_404(Post, pk=post_id, author=request.user)
    post.delete()
    messages.success(request, 'Your post has been deleted.')
    return redirect('profile', username=request.user.username)


@login_required
@require_POST
def toggle_like(request, post_id):
    get_object_or_404(Post, pk=post_id)
    like, created = Like.objects.get_or_create(user=request.user, post_id=post_id)
    if not created:
        like.delete()
    return safe_next_redirect(request)


@login_required
@require_POST
def add_comment(request, post_id):
    post = get_object_or_404(Post, pk=post_id)
    form = CommentForm(request.POST)
    if form.is_valid():
        comment = form.save(commit=False)
        comment.post = post
        comment.author = request.user
        comment.save()
        messages.success(request, 'Your comment was added.')
    else:
        messages.error(request, 'Please enter a comment (up to 500 characters).')
    return safe_next_redirect(request)


@login_required
@require_POST
def delete_comment(request, comment_id):
    comment = get_object_or_404(Comment, pk=comment_id, author=request.user)
    comment.delete()
    messages.success(request, 'Your comment has been deleted.')
    return safe_next_redirect(request)


@login_required
@require_POST
def toggle_follow(request, username):
    target = get_object_or_404(User, username=username)
    if target == request.user:
        messages.error(request, 'You cannot follow yourself.')
    else:
        relation, created = Follow.objects.get_or_create(follower=request.user, following=target)
        if not created:
            relation.delete()
    return redirect('profile', username=target.username)


def follow_list(request, username, list_type):
    profile_user = get_object_or_404(User, username=username)
    if list_type == 'followers':
        users = User.objects.filter(following_relationships__following=profile_user)
        title = f'Followers of {profile_user.username}'
    elif list_type == 'following':
        users = User.objects.filter(follower_relationships__follower=profile_user)
        title = f'{profile_user.username} follows'
    else:
        raise Http404
    return render(
        request,
        'social/follow_list.html',
        {'users': users, 'title': title, 'profile_user': profile_user},
    )


def safe_next_redirect(request):
    next_url = request.POST.get('next', '')
    if next_url and url_has_allowed_host_and_scheme(
        next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return redirect(next_url)
    return redirect('feed')
