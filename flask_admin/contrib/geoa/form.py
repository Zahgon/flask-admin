from flask_admin.contrib.sqla.form import AdminModelConverter as SQLAAdminConverter
from flask_admin.model.form import converts

from .fields import GeoJSONField


class AdminModelConverter(SQLAAdminConverter):
    @converts("Geography", "Geometry")
    def convert_geom(self, column, field_args, **extra):
        pass
