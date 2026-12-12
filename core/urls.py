from django.urls import path

from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("signup/", views.signup, name="signup"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("accessibility/", views.accessibility, name="accessibility"),
    # teacher
    path("classes/new/", views.class_new, name="class_new"),
    path("classes/<int:pk>/", views.class_detail, name="class_detail"),
    path("materials/new/", views.material_new, name="material_new"),
    path("homework/new/", views.homework_new, name="homework_new"),
    path("homework/<int:pk>/edit/", views.homework_edit, name="homework_edit"),
    path("homework/<int:pk>/", views.homework_detail, name="homework_detail"),
    # student
    path("join/", views.join_class, name="join_class"),
    path("homework/<int:assignment_id>/learn/", views.learn_for_homework, name="learn_for_homework"),
    path("homework/<int:assignment_id>/do/", views.homework_do, name="homework_do"),
    path("study/<int:material_id>/", views.study_material, name="study_material"),
    path("session/<int:pk>/", views.session, name="session"),
    path("session/<int:pk>/chat/", views.session_chat, name="session_chat"),
    path("session/<int:pk>/finish/", views.finish_guided, name="finish_guided"),
    path("session/<int:pk>/practice/", views.practice_from_session, name="practice_from_session"),
    # shared
    path("submissions/<int:pk>/", views.submission, name="submission"),
    path("students/<int:user_id>/", views.student_detail, name="student_detail"),
    path("students/<int:user_id>/support/", views.student_support, name="student_support"),
]
