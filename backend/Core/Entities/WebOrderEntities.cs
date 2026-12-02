namespace TecNM.Api.Core.Entities;

/// <summary>Petición de queso hecha desde la página, con folio.</summary>
public sealed class WebOrder : AuditableEntity
{
    public const string Pending = "pending";
    public const string Confirmed = "confirmed";
    public const string Completed = "completed";
    public const string Rejected = "rejected";
    public const string Cancelled = "cancelled";
    public const string HandoffPickup = "pickup";
    public const string HandoffShipped = "shipped";

    public int Id { get; set; }
    public string Folio { get; set; } = string.Empty;
    public string CustomerName { get; set; } = string.Empty;
    public string Phone { get; set; } = string.Empty;
    public string? Email { get; set; }
    public string DeliveryType { get; set; } = Order.Pickup;
    public string? DeliveryCity { get; set; }
    public string? DeliveryAddress { get; set; }
    public DateOnly? RequestedDate { get; set; }
    public decimal TotalKg { get; set; }
    public string WebStatus { get; set; } = Pending;
    public DateOnly? ScheduledDate { get; set; }
    public decimal? ShippingCost { get; set; }
    public string? Handoff { get; set; }
    public string? CustomerNotes { get; set; }
    public string? ResponseNotes { get; set; }
    public int? CustomerId { get; set; }
    public int? OrderId { get; set; }

    public List<WebOrderItem> Items { get; set; } = [];
}

public sealed class WebOrderItem : AuditableEntity
{
    public int Id { get; set; }
    public int WebOrderId { get; set; }
    public int ProductId { get; set; }
    public decimal Quantity { get; set; }
    /// <summary>Canasta pedida por piezas: cuántas (Quantity guarda sus kg aproximados).</summary>
    public short? Pieces { get; set; }

    public Product Product { get; set; } = null!;
}
