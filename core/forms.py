from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User

from .models import Assignment, Classroom, Material, Profile


class SignupForm(UserCreationForm):
    first_name = forms.CharField(max_length=60, label="First name")
    role = forms.ChoiceField(choices=Profile.ROLES, label="I am a")
    grade_level = forms.CharField(max_length=40, required=False, help_text="Students: e.g. Grade 8")
    class_code = forms.CharField(max_length=8, required=False, help_text="Students: class code from your teacher (optional)")
    child_username = forms.CharField(max_length=150, required=False, help_text="Parents: your child's ThinkFirst username")

    class Meta:
        model = User
        fields = ["username", "first_name"]

    def clean(self):
        data = super().clean()
        if data.get("role") == Profile.PARENT:
            child = (data.get("child_username") or "").strip()
            if not User.objects.filter(username=child, profile__role=Profile.STUDENT).exists():
                self.add_error("child_username", "No student with that username.")
        code = (data.get("class_code") or "").strip().upper()
        if data.get("role") == Profile.STUDENT and code and not Classroom.objects.filter(join_code=code).exists():
            self.add_error("class_code", "No class with that code.")
        return data


class ClassroomForm(forms.ModelForm):
    class Meta:
        model = Classroom
        fields = ["name", "subject"]
        labels = {"name": "Class name (e.g. Biology, Period 3)"}


class MaterialForm(forms.ModelForm):
    pasted_text = forms.CharField(widget=forms.Textarea(attrs={"rows": 6}), required=False, label="...or paste the text")

    class Meta:
        model = Material
        fields = ["title", "file"]
        labels = {"file": "Upload a PDF, .txt or .md file"}

    def clean(self):
        data = super().clean()
        if not data.get("file") and not (data.get("pasted_text") or "").strip():
            raise forms.ValidationError("Upload a file or paste some text.")
        return data


class HomeworkForm(forms.ModelForm):
    class Meta:
        model = Assignment
        fields = ["classroom", "material", "title", "kind", "instructions", "exam_mode", "proctored", "num_questions",
                  "due_at"]
        labels = {"classroom": "Class", "material": "Learning material", "kind": "Homework type",
                  "exam_mode": "Test sheet format", "num_questions": "Test sheet: number of questions", "due_at": "Deadline",
                  "proctored": "Proctored oral final: webcam hands-visible check (on the student's device, nothing recorded)"}
        help_texts = {"exam_mode": "Only for test sheets. Oral = the student hears the questions and answers by voice."}
        widgets = {
            "exam_mode": forms.RadioSelect,
            "kind": forms.RadioSelect,
            "due_at": forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
            "instructions": forms.Textarea(attrs={"rows": 3, "placeholder": "Optional: what the AI should focus on"}),
        }

    def __init__(self, *args, teacher=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["classroom"].queryset = Classroom.objects.filter(teacher=teacher)
        self.fields["classroom"].required = True
        self.fields["material"].queryset = Material.objects.filter(owner=teacher).order_by("-created_at")
        self.fields["due_at"].required = True
        self.fields["due_at"].input_formats = ["%Y-%m-%dT%H:%M"]
        self.fields["num_questions"].widget.attrs.update(min=1, max=15)


class AccessibilityForm(forms.ModelForm):
    class Meta:
        model = Profile
        fields = ["large_text", "dyslexia_font", "high_contrast", "read_aloud"]
        labels = {"large_text": "Larger text", "dyslexia_font": "Dyslexia-friendly font",
                  "high_contrast": "High contrast", "read_aloud": "Read tutor replies aloud"}


class LearningSupportForm(forms.ModelForm):
    """Teachers and parents record a student's learning needs. The agents adapt using research-based methods."""

    learning_needs = forms.MultipleChoiceField(choices=[], required=False, widget=forms.CheckboxSelectMultiple,
                                               label="Learning needs")

    class Meta:
        model = Profile
        fields = ["learning_needs", "support_notes", "proctor_exempt", "read_aloud", "large_text", "high_contrast",
                  "dyslexia_font"]
        labels = {"proctor_exempt": "Exempt from the hands-visible check in proctored oral finals",
                  "support_notes": "Notes for the tutor (optional)", "read_aloud": "Read tutor replies aloud",
                  "large_text": "Larger text", "high_contrast": "High contrast", "dyslexia_font": "Dyslexia-friendly font"}
        help_texts = {"proctor_exempt": "For students who sign, use their hands to communicate, or use an assistive device.",
                      "support_notes": "e.g. 'prefers to answer out loud', 'IEP: chunk long tasks'.",
                      "dyslexia_font": "A student preference; research finds no reading benefit from special fonts."}
        widgets = {"support_notes": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, **kwargs):
        from agents.accommodations import CHOICES

        super().__init__(*args, **kwargs)
        self.fields["learning_needs"].choices = CHOICES
