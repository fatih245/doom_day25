from django.contrib.auth import views as auth_views
from django.urls import path

from . import views

urlpatterns = [
    path('', views.DashboardView.as_view(), name='dashboard'),
    path('entry/', views.ResultEntryView.as_view(), name='result-entry'),
    path('admin/users/', views.UserManagementView.as_view(), name='user-management'),
    path('partials/results/', views.ResultsPartialView.as_view(), name='results-partial'),
    path('partials/station/', views.StationLookupView.as_view(), name='station-lookup'),
    path('partials/registration/', views.RegistrationLookupView.as_view(), name='registration-lookup'),
    path('partials/list/add/', views.ListPanelAddView.as_view(), name='list-panel-add'),
    path(
        'partials/candidate/preview/',
        views.CandidatePreviewView.as_view(),
        name='candidate-preview',
    ),
    path('api/list-result/', views.ListResultSaveView.as_view(), name='list-result-save'),
    path('api/candidate-result/', views.CandidateResultSaveView.as_view(), name='candidate-result-save'),
    path(
        'accounts/login/',
        auth_views.LoginView.as_view(template_name='registration/login.html'),
        name='login',
    ),
    path('accounts/logout/', auth_views.LogoutView.as_view(), name='logout'),
]
