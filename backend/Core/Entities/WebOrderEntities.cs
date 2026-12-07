namespace TecNM.Api.Core.Entities;

/// <summary>Petición de queso hecha desde la página, con folio.</summary>
public sealed class WebOrder : AuditableEntity
{
    public const string Pending = "pending";
    /// <summary>No alcanzaba: el rancho propuso opciones y espera la elección del cliente.</summary>
    public const string Offered = "offered";
    public const string Confirmed = "confirmed";
    public const string Completed = "completed";
    public const string Rejected = "rejected";
    public const string Cancelled = "cancelled";
    public const string HandoffPickup = "pickup";
    public const string HandoffShipped = "shipped";
    /// <summary>Lo que hay ahora y el resto en un pedido complemento para OfferDate.</summary>
    public const string ChoiceSplit = "split";
    /// <summary>Todo junto para OfferDate.</summary>
    public const string ChoiceLater = "later";
    /// <summary>Solo lo que hay ahora; no se completa.</summary>
    public const string ChoicePartial = "partial";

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
    public DateOnly? OfferDate { get; set; }
    public string? OfferChoice { get; set; }
    /// <summary>Kilos que pidió el cliente antes de ajustar el pedido a lo que había.</summary>
    public decimal? OriginalKg { get; set; }
    /// <summary>En un complemento: el pedido original del que salió.</summary>
    public int? ParentId { get; set; }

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
    /// <summary>Lo que había de este queso cuando el rancho propuso opciones.</summary>
    public decimal? AvailableQuantity { get; set; }
    /// <summary>Canasta por pieza: false mientras Quantity es el estimado (5 kg por pieza); true cuando el rancho anotó el peso real.</summary>
    public bool Weighed { get; set; }

    /// <summary>Canasta por pieza que aún no se pesa: no tiene precio.</summary>
    public bool PendingWeight => Pieces is not null && !Weighed;

    public Product Product { get; set; } = null!;
}
