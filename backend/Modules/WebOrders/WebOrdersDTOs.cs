namespace TecNM.Api.Modules.WebOrders;

/// <summary>Renglón pedido: QSO-CAN en kg (Quantity) o en piezas (Pieces, de unos 5 kg); QSO-PAN y QSO-ASA en piezas (Quantity).</summary>
public sealed record PublicOrderLine(string? Sku, decimal? Quantity, short? Pieces = null);

/// <summary>Petición de queso desde la página. Website es un campo trampa: las personas lo dejan vacío.</summary>
public sealed record PublicOrderRequest(
    string? CustomerName,
    string? Phone,
    string? Email,
    string? DeliveryType,
    string? DeliveryCity,
    string? DeliveryAddress,
    DateOnly? RequestedDate,
    string? Notes,
    IReadOnlyList<PublicOrderLine>? Items,
    string? Website = null);

/// <summary>Lo que ve el cliente de su pedido.</summary>
public sealed record PublicOrderStatus(
    string Folio,
    string Status,
    string StatusLabel,
    decimal TotalKg,
    string DeliveryType,
    string? DeliveryCity,
    DateOnly? RequestedDate,
    DateOnly? ScheduledDate,
    decimal? ShippingCost,
    string? ResponseNotes,
    string Message);

/// <summary>Reglas de la página según los kilos, para mostrarlas al cliente.</summary>
public sealed record PublicOrderRules(decimal ImmediateMaxKg, decimal DateMaxKg, int MaxDaysAhead, decimal DeliveryMinKg, IReadOnlyList<string> DeliveryCities,
    IReadOnlyList<PublicProduct> Products);

/// <summary>ApproxPieceKg: peso aproximado de una pieza de canasta, para pedirla por piezas.</summary>
public sealed record PublicProduct(string Sku, string Name, string SaleUnit, decimal? UnitPrice, decimal? PieceWeightKg, decimal? ApproxPieceKg);

public sealed record WebOrderLine(int ProductId, string Sku, string ProductName, string SaleUnit, decimal Quantity, decimal Kg, decimal? UnitPrice, decimal Total, short? Pieces = null);

public sealed record WebOrderDetail(
    int Id,
    string Folio,
    DateTime ReceivedAt,
    string CustomerName,
    string Phone,
    string? Email,
    string DeliveryType,
    string? DeliveryCity,
    string? DeliveryAddress,
    DateOnly? RequestedDate,
    decimal TotalKg,
    decimal Total,
    string Status,
    string Rule,
    DateOnly? ScheduledDate,
    decimal? ShippingCost,
    string? Handoff,
    string? CustomerNotes,
    string? ResponseNotes,
    int? CustomerId,
    int? OrderId,
    IReadOnlyList<WebOrderLine> Lines);

public sealed record WebOrdersSummary(int Pending, int Confirmed, int DueToday);

/// <summary>Confirmar: fecha de entrega o de apartado, costo de envío (si se envía) y mensaje al cliente.</summary>
public sealed record ConfirmWebOrderRequest(DateOnly? ScheduledDate, decimal? ShippingCost, string? ResponseNotes);

/// <summary>Concluir: se dejó aquí («pickup») o se envió («shipped»), con su forma de pago.</summary>
public sealed record CompleteWebOrderRequest(string? Handoff, string? PaymentMethod, DateOnly? DeliveredOn);

public sealed record RejectWebOrderRequest(string? ResponseNotes);
