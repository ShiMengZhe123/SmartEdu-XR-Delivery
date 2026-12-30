from django.urls import path

from . import device_views


urlpatterns = [
    path("", device_views.equipment_index, name="equipment_index"),
    path("cycling/", device_views.ride_index, name="equipment_rides"),
    path("cycling/<slug:activity_id>/", device_views.ride_detail, name="equipment_ride"),
    path("cycling/<slug:activity_id>/narration/", device_views.narration, name="equipment_narration"),
    path("ar-motion/", device_views.motion_screen, name="equipment_motion"),
    path("sand-table/", device_views.sand_table, name="equipment_sand"),
    path("slide-screen/", device_views.slide_screen, name="equipment_slide"),
]
