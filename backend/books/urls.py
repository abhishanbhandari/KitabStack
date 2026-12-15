from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import platform, views

router = DefaultRouter()
router.register('books', views.BookViewSet, basename='book')
router.register('authors', views.AuthorViewSet, basename='author')
router.register('categories', views.CategoryViewSet, basename='category')
router.register('favourites', views.FavouriteViewSet, basename='favourite')
router.register('reviews', views.ReviewViewSet, basename='review')
router.register('reading-progress', views.ReadingProgressViewSet, basename='reading-progress')
router.register('bookmarks', views.BookmarkViewSet, basename='bookmark')
router.register('annotations', views.ReaderAnnotationViewSet, basename='annotation')
router.register('shelves', views.ShelfViewSet, basename='shelf')
router.register('author-follows', views.AuthorFollowViewSet, basename='author-follow')
router.register('reader-follows', views.ReaderFollowViewSet, basename='reader-follow')
router.register('clubs', views.ReadingClubViewSet, basename='club')
router.register('discussions', views.DiscussionViewSet, basename='discussion')
router.register('challenges', views.ReadingChallengeViewSet, basename='challenge')
router.register('loans', views.LoanViewSet, basename='loan')
router.register('holds', views.HoldViewSet, basename='hold')
router.register('cart', views.CartItemViewSet, basename='cart')
router.register('wishlist', views.WishlistItemViewSet, basename='wishlist')
router.register('notifications', views.NotificationViewSet, basename='notification')

router.register('works', platform.WorkViewSet, basename='work')
router.register('collections', platform.CollectionViewSet, basename='collection')
router.register('reading-status', platform.ReadingStatusViewSet, basename='reading-status')
router.register('catalog-issues', platform.IssueViewSet, basename='catalog-issue')
router.register('catalog-edits', platform.CatalogEditViewSet, basename='catalog-edit')

urlpatterns = [
    path('readers/<str:username>/', platform.PublicProfileDetail.as_view(), name='reader-detail'),
    path('readers/<str:username>/avatar/', platform.reader_avatar, name='reader-avatar'),
    path('public-shelves/<int:pk>/', platform.PublicShelfDetail.as_view(), name='public-shelf'),
    path('staff/summary/', platform.staff_summary, name='staff-summary'),
    path('staff/import/', platform.catalog_import, name='staff-import'),
    path('', include(router.urls)),
    path('reader-preferences/', views.reader_preferences, name='reader-preferences'),
    path('reading-goal/', views.reading_goal, name='reading-goal'),
    path('public-profile/', views.public_profile, name='public-profile'),
]
