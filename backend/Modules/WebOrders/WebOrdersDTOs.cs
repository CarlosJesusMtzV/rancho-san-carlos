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

/// <summary>Un queso del pedido como lo ve el cliente; Available es lo que había cuando el rancho propuso opciones.</summary>
public sealed record PublicOrderLineStatus(string ProductName, string SaleUnit, decimal Quantity, decimal Kg, short? Pieces, decimal? Available, decimal? AvailableKg);

/// <summary>Lo que ve el cliente de su pedido. Con estado «offered» elige entre «split», «later» o «partial».</summary>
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
    string Message,
    IReadOnlyList<PublicOrderLineStatus> Lines,
    DateOnly? OfferDate = null,
    decimal? AvailableKg = null,
    string? OfferChoice = null,
    decimal? OriginalKg = null,
    string? FollowUpFolio = null,
    string? ParentFolio = null);

/// <summary>Elección del cliente cuando no alcanzaba: «split», «later» o «partial».</summary>
public sealed record PublicChoiceRequest(string? Phone, string? Choice);

/// <summary>Lo que la página necesita para pedir: hasta cuántos días adelante, envío y precios vigentes.</summary>
public sealed record PublicOrderRules(int MaxDaysAhead, decimal DeliveryMinKg, IReadOnlyList<string> DeliveryCities, IReadOnlyList<PublicProduct> Products);

/// <summary>ApproxPieceKg: peso aproximado de una pieza de canasta, para pedirla por piezas.</summary>
public sealed record PublicProduct(string Sku, string Name, string SaleUnit, decimal? UnitPrice, decimal? PieceWeightKg, decimal? ApproxPieceKg);

/// <summary>Available: existencia actual (solo en pedidos por atender). OfferedQuantity: lo que había al proponer.</summary>
public sealed record WebOrderLine(int ProductId, string Sku, string ProductName, string SaleUnit, decimal Quantity, decimal Kg, decimal? UnitPrice, decimal Total, short? Pieces = null,
    decimal? Available = null, decimal? OfferedQuantity = null);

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
    DateOnly? ScheduledDate,
    decimal? ShippingCost,
    string? Handoff,
    string? CustomerNotes,
    string? ResponseNotes,
    int? CustomerId,
    int? OrderId,
    IReadOnlyList<WebOrderLine> Lines,
    DateOnly? OfferDate,
    string? OfferChoice,
    decimal? OriginalKg,
    string? ParentFolio,
    string? FollowUpFolio,
    bool Short);

/// <summary>Offered: propuestas que esperan la elección del cliente.</summary>
public sealed record WebOrdersSummary(int Pending, int Confirmed, int DueToday, int Offered);

/// <summary>Proponer cuando no alcanza: día para lo que falta (o para todo), envío y mensaje.</summary>
public sealed record OfferWebOrderRequest(DateOnly? OfferDate, decimal? ShippingCost, string? ResponseNotes);

/// <summary>Lo que eligió el cliente (si contestó por WhatsApp o teléfono): «split», «later» o «partial».</summary>
public sealed record ChooseWebOrderRequest(string? Choice);

/// <summary>Confirmar: fecha de entrega o de apartado, costo de envío (si se envía) y mensaje al cliente.</summary>
public sealed record ConfirmWebOrderRequest(DateOnly? ScheduledDate, decimal? ShippingCost, string? ResponseNotes);

/// <summary>Concluir: se dejó aquí («pickup») o se envió («shipped»), con su forma de pago.</summary>
public sealed record CompleteWebOrderRequest(string? Handoff, string? PaymentMethod, DateOnly? DeliveredOn);

public sealed record RejectWebOrderRequest(string? ResponseNotes);
