# Errors

Every error vecscript raises on purpose lives in `vecscript.errors` (`vs.errors.ThemeError`, ...). Each
subclasses the built-in exception a caller would expect, so `except ValueError` keeps working.

```{eval-rst}
.. automodule:: vecscript.errors
   :members:
```
