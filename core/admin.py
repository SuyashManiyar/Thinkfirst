from django.contrib import admin

from . import models

for m in [models.Profile, models.Classroom, models.StudentPersona, models.Material, models.Assignment,
          models.StudySession, models.ChatMessage, models.Submission, models.Evaluation, models.Report,
          models.ConceptProgress, models.AgentRun]:
    admin.site.register(m)
