from flask_wtf import FlaskForm
from wtforms import (StringField, TextAreaField, SelectField, PasswordField,
                     SubmitField, FileField, HiddenField, BooleanField)
from wtforms.validators import (DataRequired, Email, Length, Optional,
                                 ValidationError, EqualTo, Regexp)
from models import Category, User
from flask import current_app


class LoginForm(FlaskForm):
    username = StringField("Username", validators=[DataRequired(), Length(min=3, max=50)])
    password = PasswordField("Password", validators=[DataRequired()])
    submit = SubmitField("Sign In")


class ItemForm(FlaskForm):
    category_id = SelectField("Category", coerce=str, validators=[DataRequired()], validate_choice=False)
    fullname = StringField("Your Full Name", validators=[DataRequired(), Length(max=100)])
    title = StringField("Item Title", validators=[DataRequired(), Length(max=200)])
    description = TextAreaField("Description", validators=[DataRequired(), Length(max=2000)])
    contact = StringField("Contact Information", validators=[DataRequired(), Length(max=200)])
    status = SelectField("Status", choices=[(0, "Pending"), (1, "Published"), (2, "Claimed")], coerce=int, default=0)
    image = FileField("Item Image (Optional)")
    submit = SubmitField("Submit")


class CategoryForm(FlaskForm):
    name = StringField("Category Name", validators=[DataRequired(), Length(max=100)])
    description = TextAreaField("Description", validators=[Optional(), Length(max=500)])
    status = SelectField("Status", choices=[(1, "Active"), (0, "Inactive")], coerce=int, default=1)
    submit = SubmitField("Save")

    def validate_name(self, field):
        existing = Category.query.filter(db.func.lower(Category.name) == field.data.lower()).first()
        if existing and (not hasattr(self, 'obj') or self.obj != existing):
            raise ValidationError("Category name already exists.")


class InquiryForm(FlaskForm):
    fullname = StringField("Your Full Name", validators=[DataRequired(), Length(max=100)])
    contact = StringField("Contact Number", validators=[DataRequired(), Length(max=200)])
    email = StringField("Email Address", validators=[DataRequired(), Email(), Length(max=100)])
    message = TextAreaField("Message", validators=[DataRequired(), Length(max=2000)])
    submit = SubmitField("Send Message")


class UserForm(FlaskForm):
    username = StringField("Username", validators=[DataRequired(), Length(min=3, max=50)])
    firstname = StringField("First Name", validators=[DataRequired(), Length(max=50)])
    lastname = StringField("Last Name", validators=[DataRequired(), Length(max=50)])
    email = StringField("Email", validators=[DataRequired(), Email(), Length(max=100)])
    password = PasswordField("Password", validators=[Optional(), Length(min=6)])
    confirm_password = PasswordField("Confirm Password", validators=[Optional(), EqualTo("password")])
    type = SelectField("Role", choices=[(1, "Administrator"), (0, "Staff")], coerce=int, default=0)
    submit = SubmitField("Save")

    def validate_username(self, field):
        existing = User.query.filter(db.func.lower(User.username) == field.data.lower()).first()
        if existing and (not hasattr(self, 'obj') or self.obj != existing):
            raise ValidationError("Username already exists.")

    def validate_email(self, field):
        existing = User.query.filter(db.func.lower(User.email) == field.data.lower()).first()
        if existing and (not hasattr(self, 'obj') or self.obj != existing):
            raise ValidationError("Email already registered.")


class SystemInfoForm(FlaskForm):
    site_name = StringField("Site Name", validators=[DataRequired(), Length(max=100)])
    short_name = StringField("Short Name", validators=[DataRequired(), Length(max=20)])
    logo = FileField("Logo Image")
    contact_email = StringField("Contact Email", validators=[DataRequired(), Email(), Length(max=100)])
    contact_phone = StringField("Contact Phone", validators=[Optional(), Length(max=50)])
    address = StringField("Address", validators=[Optional(), Length(max=200)])
    submit = SubmitField("Save")


class PageEditForm(FlaskForm):
    content = TextAreaField("Content", validators=[DataRequired()])
    submit = SubmitField("Save")


class DeleteForm(FlaskForm):
    id = HiddenField("ID", validators=[DataRequired()])
    submit = SubmitField("Delete", render_kw={"class": "btn btn-danger", "data-confirm": "Are you sure?"})

from flask_sqlalchemy import SQLAlchemy
db = SQLAlchemy()