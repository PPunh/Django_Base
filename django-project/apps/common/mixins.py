# coding=utf-8
from django.db import models
from django.http import HttpResponseRedirect
from django.contrib.auth import get_user_model
from django.db import transaction
from django.forms import BaseFormSet
from django.forms import inlineformset_factory
from django.views.generic import CreateView, UpdateView
from django.contrib import messages
from django.core.exceptions import ValidationError, ObjectDoesNotExist
from django.shortcuts import redirect
from django.db.models import Q
from django.apps import apps
from apps.employee.models import EmployeeModel
from django.contrib.auth.mixins import UserPassesTestMixin
from django.core.exceptions import PermissionDenied
from django.utils.translation import gettext_lazy as _


class SingleInlineFormsetMixin:
    """
    A mixin for CreateView and UpdateView to handle a single inline formset.
    Requires `inline_formset_class` to be defined on the view.
    The formset will be available in the template context as 'inline_formset'.
    """
    inline_formset_class = None # this must be defined on the view

    def get_context_data(self, **kwargs):
        # Call the super method to get the default context (includes 'form')
        data = super().get_context_data(**kwargs)

        # Ensure inline_formset_class is set
        if self.inline_formset_class is None:
            raise NotImplementedError(
                "You must set `inline_formset_class` on views inheriting from SingleInlineFormsetMixin."
            )
        if not issubclass(self.inline_formset_class, BaseFormSet):
             raise TypeError(
                "`inline_formset_class` must be a subclass of django.forms.BaseFormSet."
            )

        # Get the formset instance, similar to how CreateView/UpdateView get the main form
        # self.object will be None for CreateView initially, but populated for UpdateView
        if self.request.method == 'POST':
            data['inline_formset'] = self.inline_formset_class(
                self.request.POST, # get POST data
                self.request.FILES, # get file data as file is not included with POST data
                instance=getattr(self, 'object', None) # Pass instance if it exists
            )
        else: # if it is method = GET
            data['inline_formset'] = self.inline_formset_class(instance=getattr(self, 'object', None))

        return data

    def form_valid(self, form):
        # Get the context data which now includes our formset
        context = self.get_context_data()
        inline_formset = context['inline_formset']

        with transaction.atomic():
            # Save the main form first.
            # For CreateView, this creates the new parent object and sets self.object.
            # For UpdateView, this updates the existing parent object (self.object is already set).
            self.object = form.save()

            # Crucially, link the formset's instances to the now-saved parent object.
            # This handles the foreign key relationship for new and updated child forms.
            inline_formset.instance = self.object

            # Validate the formset. If valid, save it.
            if inline_formset.is_valid():
                inline_formset.save()
            else:
                # If formset is invalid, return form_invalid for the main form.
                # This will re-render the template with errors on both forms.
                return self.form_invalid(form)

        # Call the super's form_valid to handle successful redirect etc.
        return super().form_valid(form)


class MultiFormMixin:
    """
    Mixin for supporting other forms (ModelForm) along with the main form on the same page.
    """
    inline_forms_config = []  # Architecture: [{'form_class': FormClass, 'prefix': '...', 'context_name': '...'}]

    def get_inline_forms(self):
        # Caching the form prevents it from being reloaded, thus preserving its state and correcting errors.
        if not hasattr(self, '_inline_forms_cache'):
            self._inline_forms_cache = {}
            for config in self.inline_forms_config:
                name = config['context_name']
                form_cls = config['form_class']
                prefix = config.get('prefix')

                if self.request.method in ('POST', 'PUT'):
                    self._inline_forms_cache[name] = form_cls(
                        self.request.POST, self.request.FILES, prefix=prefix
                    )
                else:
                    self._inline_forms_cache[name] = form_cls(prefix=prefix)
        return self._inline_forms_cache

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(self.get_inline_forms())
        return context


# Multipel Inline Formset Mixin
class MultipleInlineFormsetMixin:
    """
    Enhanced mixin for CreateView and UpdateView to handle multiple inline formsets.

    Usage:
    inline_formsets = [
        {
            'model': ChildModel,
            'form': ChildModelForm,
            'extra': 1,
            'can_delete': True,
            'formset_name': 'child_formset',
            'fk_name': 'parent',  # Optional: specify if auto-detection fails
        }
    ]
    """
    inline_formsets = []

    def get_model_class(self, model_config):
        """Convert string 'app.Model' to actual model class"""
        if isinstance(model_config, str):
            try:
                app_label, model_name = model_config.split('.')
                return apps.get_model(app_label, model_name)
            except ValueError:
                raise ValueError(
                    _("Model string '{model_config}' must be in format 'app_name.ModelName'").format(model_config=model_config)
                )
        return model_config

    def get_foreign_key_field(self, formset_config):
        """Find foreign key field that points from child model to parent model"""

        if 'fk_name' in formset_config:
            return formset_config['fk_name']

        model = self.get_model_class(formset_config['model'])
        parent_model = self.model
        priority_fields = ['user']
        fields = model._meta.get_fields()

        # 1. Find the OneToOneField that points to the parent first.
        for field in fields:
            if (isinstance(field, models.OneToOneField) and
                    field.related_model == parent_model and
                    hasattr(field, 'name')):
                return field.name

        # 2. Find from the field name that is defined in priority
        for name in priority_fields:
            for field in fields:
                if (hasattr(field, 'related_model') and
                        field.related_model == parent_model and
                        field.name == name):
                    return field.name

        # 3. Find another field that points to the parent, except for audit fields.
        audit_fields = ['created_by', 'updated_by', 'deleted_by']
        for field in fields:
            if (hasattr(field, 'related_model') and
                    field.related_model == parent_model and
                    hasattr(field, 'name') and
                    field.name not in audit_fields):
                return field.name

        # 4. Absolute fallback
        for field in fields:
            if (hasattr(field, 'related_model') and
                    field.related_model == parent_model and
                    hasattr(field, 'name')):
                return field.name

        raise ValueError(
            f"Could not find foreign key field in {model.__name__} "
            f"that points to {parent_model.__name__}. "
            f"Please specify 'fk_name' in your formset configuration."
        )

    def create_formset_class(self, formset_config):
        """Create formset class from config"""

        model = self.get_model_class(formset_config['model'])
        fk_name = self.get_foreign_key_field({**formset_config, 'model': model})

        factory_kwargs = dict(
            parent_model=self.model,
            model=model,
            form=formset_config.get('form'),
            extra=formset_config.get('extra', 1),
            can_delete=formset_config.get('can_delete', True),
            can_order=formset_config.get('can_order', False),
            max_num=formset_config.get('max_num', None),
            min_num=formset_config.get('min_num', None),
            validate_max=formset_config.get('validate_max', False),
            validate_min=formset_config.get('validate_min', False),
            fk_name=fk_name,
        )

        if formset_config.get('exclude'):
            factory_kwargs['exclude'] = formset_config['exclude']
        else:
            factory_kwargs['fields'] = formset_config.get('fields', '__all__')

        return inlineformset_factory(**factory_kwargs)

    def get_formset_instances(self):
        """
        Cache formset instances in self._formset_instances
        to prevent creating formset multiple times between get_context_data and form_valid
        which may cause validation state mismatch
        """
        if not hasattr(self, '_formset_instances'):
            self._formset_instances = {}
            for formset_config in self.inline_formsets:
                formset_name = formset_config.get('formset_name')
                if not formset_name:
                    raise ValueError("Each formset configuration must have a 'formset_name'")

                FormsetClass = self.create_formset_class(formset_config)

                if self.request.method == 'POST':
                    formset = FormsetClass(
                        self.request.POST,
                        self.request.FILES,
                        instance=getattr(self, 'object', None),
                    )
                else:
                    formset = FormsetClass(
                        instance=getattr(self, 'object', None),
                    )

                self._formset_instances[formset_name] = formset

        return self._formset_instances

    def get_context_data(self, **kwargs):
        data = super().get_context_data(**kwargs)

        if not self.inline_formsets:
            return data

        for formset_name, formset in self.get_formset_instances().items():
            data[formset_name] = formset

        return data

    def form_valid(self, form):
        if not self.inline_formsets:
            return super().form_valid(form)

        # 1. Grab current POST-bound instances from the cache
        formset_instances = self.get_formset_instances()

        # 2. Check validity BEFORE saving the parent or resetting the cache
        #    (validating first avoids the need to roll back, and keeps
        #    formset input data + validation errors intact for re-render)
        all_valid = all(fs.is_valid() for fs in formset_instances.values())

        if not all_valid:
            # Render immediately. The cache stays intact, preserving all
            # input data and validation errors in the response.
            return self.render_to_response(self.get_context_data(form=form))

        # 3. Everything is valid -> Save parent + formsets in one transaction
        with transaction.atomic():
            self.object = form.save()

            # Now update the parent instance on each formset since a
            # CreateView now has a PK
            for formset in formset_instances.values():
                formset.instance = self.object
                formset.save()

        return HttpResponseRedirect(self.get_success_url())


# Multipel Inline Formset Mixin
class MultiFormsetMixin:
    """
    Enhanced mixin for CreateView and UpdateView to handle multiple inline formsets.

    Usage:
    inline_formsets = [
        {
            'model': ChildModel,
            'form': ChildModelForm,
            'extra': 1,
            'can_delete': True,
            'formset_name': 'child_formset',
            'fk_name': 'parent',  # Optional: specify if auto-detection fails
        }
    ]
    """
    inline_formsets = []

    def get_model_class(self, model_config):
        """Convert string 'app.Model' to actual model class"""
        if isinstance(model_config, str):
            try:
                app_label, model_name = model_config.split('.')
                return apps.get_model(app_label, model_name)
            except ValueError:
                raise ValueError(
                    _("Model string '{model_config}' must be in format 'app_name.ModelName'").format(model_config=model_config)
                )
        return model_config

    def get_foreign_key_field(self, formset_config):
        """Find foreign key field that points from child model to parent model"""

        if 'fk_name' in formset_config:
            return formset_config['fk_name']

        model = self.get_model_class(formset_config['model'])
        parent_model = self.model
        priority_fields = ['user', 'profile', 'employee']
        fields = model._meta.get_fields()

        # 1. Find the OneToOneField that points to the parent first.
        for field in fields:
            if (isinstance(field, models.OneToOneField) and
                    field.related_model == parent_model and
                    hasattr(field, 'name')):
                return field.name

        # 2. Find from the field name that is defined in priority
        for name in priority_fields:
            for field in fields:
                if (hasattr(field, 'related_model') and
                        field.related_model == parent_model and
                        field.name == name):
                    return field.name

        # 3. Find another field that points to the parent, except for audit fields.
        audit_fields = ['created_by', 'updated_by', 'deleted_by']
        for field in fields:
            if (hasattr(field, 'related_model') and
                    field.related_model == parent_model and
                    hasattr(field, 'name') and
                    field.name not in audit_fields):
                return field.name

        # 4. Absolute fallback
        for field in fields:
            if (hasattr(field, 'related_model') and
                    field.related_model == parent_model and
                    hasattr(field, 'name')):
                return field.name

        raise ValueError(
            f"Could not find foreign key field in {model.__name__} "
            f"that points to {parent_model.__name__}. "
            f"Please specify 'fk_name' in your formset configuration."
        )

    def create_formset_class(self, formset_config):
        """Create formset class from config"""

        model = self.get_model_class(formset_config['model'])
        fk_name = self.get_foreign_key_field({**formset_config, 'model': model})

        factory_kwargs = dict(
            parent_model=self.model,
            model=model,
            form=formset_config.get('form'),
            extra=formset_config.get('extra', 1),
            can_delete=formset_config.get('can_delete', True),
            can_order=formset_config.get('can_order', False),
            max_num=formset_config.get('max_num', None),
            min_num=formset_config.get('min_num', None),
            validate_max=formset_config.get('validate_max', False),
            validate_min=formset_config.get('validate_min', False),
            fk_name=fk_name,
        )

        if formset_config.get('exclude'):
            factory_kwargs['exclude'] = formset_config['exclude']
        else:
            factory_kwargs['fields'] = formset_config.get('fields', '__all__')

        return inlineformset_factory(**factory_kwargs)

    def get_formset_instances(self):
        """
        Cache formset instances in self._formset_instances
        to prevent creating formset multiple times between get_context_data and form_valid
        which may cause validation state mismatch
        """
        if not hasattr(self, '_formset_instances'):
            self._formset_instances = {}
            for formset_config in self.inline_formsets:
                formset_name = formset_config.get('formset_name')
                if not formset_name:
                    raise ValueError("Each formset configuration must have a 'formset_name'")

                FormsetClass = self.create_formset_class(formset_config)

                if self.request.method == 'POST':
                    formset = FormsetClass(
                        self.request.POST,
                        self.request.FILES,
                        instance=getattr(self, 'object', None),
                    )
                else:
                    formset = FormsetClass(
                        instance=getattr(self, 'object', None),
                    )

                self._formset_instances[formset_name] = formset

        return self._formset_instances

    def get_context_data(self, **kwargs):
        data = super().get_context_data(**kwargs)

        if not self.inline_formsets:
            return data

        for formset_name, formset in self.get_formset_instances().items():
            data[formset_name] = formset

        return data

    def form_valid(self, form):
        if not self.inline_formsets:
            return super().form_valid(form)

        # 1. Grab current POST-bound instances from the cache cache
        formset_instances = self.get_formset_instances()

        # 2. Check validity BEFORE saving the parent or resetting the cache
        all_valid = all(fs.is_valid() for fs in formset_instances.values())

        if not all_valid:
            # Render immediately. The cache stays intact, preserving all input data and validation errors!
            return self.render_to_response(self.get_context_data(form=form))

        # 3. Everything is valid -> Save sequentially inside a clean transaction block
        with transaction.atomic():
            self.object = form.save()

            # Now update the parent instance on each formset since CreateView now has a PK
            for formset in formset_instances.values():
                formset.instance = self.object
                formset.save()

        return HttpResponseRedirect(self.get_success_url())



# Search Filter Mixin
class SearchFilterMixin:
    """
        Generic search filter mixin:
        View set:
            - model
            - search_fields:
            - status_field
            - status_choices
    """
    status_field = 'status'
    search_param = 'search'
    search_fields = []
    status_choices = []
    default_status = None
    list_display = [] # Set the fields to display in the list view

    def get_verbose_name(self, model, field_path):
        # Get verbose name from model field (Supports nested fields like 'field__subfield)
        try:
            parts = field_path.split('__')
            field = model._meta.get_field(parts[0])

            if len(parts) > 1 and field.is_relation:
                return self.get_verbose_name(field.related_model, '__'.join(parts[1:]))
            return field.verbose_name
        except Exception:
            # Return field name if not found
            return field_path.replace('__', ' ').replace('_', ' ').capitalize()

    def get_queryset(self):
        queryset = super().get_queryset()

        # Status Filter
        status = self.request.GET.get(self.status_field) or self.default_status
        if status:
            queryset = queryset.filter(**{self.status_field: status})

        # Search Filter
        search_query = self.request.GET.get(self.search_param)
        if search_query and self.search_fields:
            q_obj = Q()
            for field in self.search_fields:
                q_obj |= Q(**{f"{field}__icontains": search_query})
            queryset = queryset.filter(q_obj)
        return queryset


    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # status dropdown
        context['status_choices'] = self.status_choices
        context['current_status'] = self.request.GET.get(self.status_field) or self.default_status
        context['status_field'] = self.status_field

        # Search Filter
        context['search_param'] = self.search_param
        context['search_query'] = self.request.GET.get(self.search_param, '')

        # Create Headers for list view autometically
        if self.list_display:
            context["headers"] = [
                {
                    'field':field,
                    'label':self.get_verbose_name(self.model, field)
                }
                for field in self.list_display
            ]
        return context
