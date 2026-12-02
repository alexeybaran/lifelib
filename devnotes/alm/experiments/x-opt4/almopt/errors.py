"""Errors raised by almopt -- each names the expression, index, label or row involved.

All derive from ``MandateError`` (itself a ``ValueError``, so code that caught ValueError from
X-OPT2's layer still does)."""


class MandateError(ValueError):
    """Base class: a mandate is written in a way almopt cannot turn into a linear program."""


class LabelError(MandateError, KeyError):
    """A label, attribute or label space does not match (wrong label, missing attribute,
    data that lacks a row the expression has, two different keyed spaces combined)."""

    def __str__(self):                       # KeyError would quote the message
        return str(self.args[0]) if self.args else ''


class ShapeError(MandateError):
    """An array's length does not match the rows it is applied to, or an expression has more
    than one row where one is needed (an objective term, a stacked expression)."""


class NonLinearError(MandateError, TypeError):
    """The expression is not linear (product of two expressions with variables) or not
    convex where an epigraph is used (|x| >= b, maximize max(...))."""


class StructureChanged(MandateError):
    """Update mode: the new data changed the model's structure where the caller said it must
    not (``Session.solve(..., expect='same')``) or an input outside ``changing=`` changed."""
