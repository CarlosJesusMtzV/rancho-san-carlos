using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;
using TecNM.Api.Core.Entities;

namespace TecNM.Api.Data.Configurations;

public sealed class WebOrderConfiguration : IEntityTypeConfiguration<WebOrder>
{
    public void Configure(EntityTypeBuilder<WebOrder> builder)
    {
        builder.ToTable("web_orders");
        builder.Property(order => order.TotalKg).HasPrecision(8, 2);
        builder.Property(order => order.ShippingCost).HasPrecision(10, 2);
        builder.Property(order => order.OriginalKg).HasPrecision(8, 2);
        builder.HasMany(order => order.Items).WithOne().HasForeignKey(item => item.WebOrderId);
        builder.HasQueryFilter(order => order.DeletedAt == null);
    }
}

public sealed class WebOrderItemConfiguration : IEntityTypeConfiguration<WebOrderItem>
{
    public void Configure(EntityTypeBuilder<WebOrderItem> builder)
    {
        builder.ToTable("web_order_items");
        builder.Property(item => item.Quantity).HasPrecision(10, 3);
        builder.Property(item => item.AvailableQuantity).HasPrecision(10, 3);
        builder.Ignore(item => item.PendingWeight);
        builder.HasOne(item => item.Product).WithMany().HasForeignKey(item => item.ProductId);
        builder.HasQueryFilter(item => item.DeletedAt == null);
    }
}
