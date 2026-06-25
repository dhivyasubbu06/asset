from django.contrib import admin
from apps.assets.models import Category, Asset, AssetHealthHistory


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'depreciation_rate_annual', 'useful_life_years', 'created_at')
    search_fields = ('name', 'description')
    ordering = ('name',)


@admin.register(Asset)
class AssetAdmin(admin.ModelAdmin):
    list_display = (
        'asset_code', 'asset_name', 'category', 'serial_number',
        'purchase_cost', 'location', 'status', 'health_score', 'health_status', 'is_deleted', 'created_at'
    )
    list_filter = ('status', 'category', 'location', 'health_status', 'is_deleted')
    search_fields = ('asset_code', 'asset_name', 'serial_number', 'brand', 'model', 'vendor')
    readonly_fields = ('asset_code', 'health_score', 'health_status', 'last_health_calculated', 'created_at', 'updated_at')
    ordering = ('-purchase_date',)

    actions = ['soft_delete_action', 'restore_action']

    def get_queryset(self, request):
        # Allow viewing soft-deleted assets in Django Admin
        return self.model.all_objects.all()

    @admin.action(description="Soft delete selected assets")
    def soft_delete_action(self, request, queryset):
        queryset.update(is_deleted=True)
        self.message_user(request, "Selected assets have been soft deleted.")

    @admin.action(description="Restore selected soft-deleted assets")
    def restore_action(self, request, queryset):
        queryset.update(is_deleted=False)
        self.message_user(request, "Selected assets have been restored.")


@admin.register(AssetHealthHistory)
class AssetHealthHistoryAdmin(admin.ModelAdmin):
    list_display = ('asset', 'score', 'status', 'recorded_at')
    list_filter = ('status', 'recorded_at')
    search_fields = ('asset__asset_code', 'asset__asset_name')
    readonly_fields = ('recorded_at', 'created_at', 'updated_at')

