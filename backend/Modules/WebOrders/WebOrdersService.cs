using System.Text.RegularExpressions;
using Microsoft.EntityFrameworkCore;
using TecNM.Api.Core;
using TecNM.Api.Core.Entities;
using TecNM.Api.Core.Errors;
using TecNM.Api.Data;
using TecNM.Api.Modules.Realtime;
using TecNM.Api.Modules.Sales;

namespace TecNM.Api.Modules.WebOrders;

/// <summary>
/// Pedidos de queso desde la página (canasta en kg, panela 1 kg y asadero 0.5 kg por pieza). El cliente pide la
/// cantidad que quiera y, si quiere, el día; el rancho confirma o, si no alcanza, propone opciones y el cliente
/// elige: lo que hay y el resto otro día, todo otro día o solo lo que hay. Envío solo a Monclova o Frontera,
/// con más de 6 kg y costo cotizado aparte. Al confirmar se aparta el queso si lo hay; al concluir queda la venta.
/// </summary>
public sealed partial class WebOrdersService(TecNMDbContext db, SalesService sales, WebOrderNotifier notifier)
{
    public const int MaxDaysAhead = 30;
    private const int MaxScheduleDays = 60;
    public const decimal DeliveryMinKg = 6m;
    public static readonly string[] DeliveryCities = ["Monclova", "Frontera"];
    private const decimal MaxKg = 300m;
    /// <summary>Peso aproximado de una pieza de canasta; el total exacto se cobra al pesarla.</summary>
    public const decimal CanastaPieceKg = 5m;
    private const int ParticularCustomerType = 3;
    private static readonly string[] CheeseSkus = ["QSO-CAN", "QSO-PAN", "QSO-ASA"];

    [GeneratedRegex(@"^[0-9 +()\-]{10,20}$")]
    private static partial Regex PhonePattern();

    [GeneratedRegex(@"^[^@\s]+@[^@\s]+\.[^@\s]+$")]
    private static partial Regex EmailPattern();

    // ------------------------------------------------------------------ Página pública

    public async Task<PublicOrderRules> GetRulesAsync(CancellationToken cancellationToken)
    {
        var products = await db.Products.AsNoTracking()
            .Where(product => CheeseSkus.Contains(product.Sku))
            .OrderBy(product => product.Sku)
            .Select(product => new PublicProduct(product.Sku, product.Name, product.SaleUnit, product.UnitPrice, product.PieceWeightKg, product.Sku == "QSO-CAN" ? CanastaPieceKg : null))
            .ToListAsync(cancellationToken);
        return new PublicOrderRules(MaxDaysAhead, DeliveryMinKg, DeliveryCities, products);
    }

    public async Task<PublicOrderStatus> CreatePublicAsync(PublicOrderRequest request, CancellationToken cancellationToken)
    {
        if (!string.IsNullOrEmpty(request.Website))
        {
            throw ApiException.BadRequest("No se pudo enviar el pedido.");
        }

        var name = TextInput.Clean(request.CustomerName) ?? throw ApiException.BadRequest("Escribe tu nombre.");
        if (name.Length > 120)
        {
            throw ApiException.BadRequest("El nombre admite hasta 120 caracteres.");
        }

        var phone = TextInput.Clean(request.Phone) ?? throw ApiException.BadRequest("Escribe tu teléfono para confirmarte el pedido.");
        if (!PhonePattern().IsMatch(phone) || Digits(phone).Length < 10)
        {
            throw ApiException.BadRequest("Escribe un teléfono de 10 dígitos.");
        }

        var email = TextInput.Clean(request.Email);
        if (email is not null && (email.Length > 254 || !EmailPattern().IsMatch(email)))
        {
            throw ApiException.BadRequest("El correo no es válido.");
        }

        var notes = TextInput.Clean(request.Notes);
        if (notes?.Length > 255)
        {
            throw ApiException.BadRequest("Las notas admiten hasta 255 caracteres.");
        }

        var lines = await ValidateLinesAsync(request.Items, cancellationToken);
        var totalKg = lines.Sum(line => line.Kg);
        if (totalKg > MaxKg)
        {
            throw ApiException.Unprocessable($"Para más de {MaxKg:0} kg llámanos directamente.");
        }

        var deliveryType = (TextInput.Clean(request.DeliveryType) ?? Order.Pickup).ToLowerInvariant();
        string? city = null;
        string? address = null;
        if (deliveryType == Order.HomeDelivery)
        {
            if (totalKg <= DeliveryMinKg)
            {
                throw ApiException.Unprocessable($"El envío es para pedidos de más de {DeliveryMinKg:0} kg; con {Kg(totalKg)} pásalo a recoger a Castaños.");
            }

            city = DeliveryCities.FirstOrDefault(item => string.Equals(item, TextInput.Clean(request.DeliveryCity), StringComparison.OrdinalIgnoreCase))
                ?? throw ApiException.Unprocessable("Solo enviamos a Monclova o a Frontera.");
            address = TextInput.Clean(request.DeliveryAddress) ?? throw ApiException.BadRequest("Escribe la dirección de entrega.");
            if (address.Length > 255)
            {
                throw ApiException.BadRequest("La dirección admite hasta 255 caracteres.");
            }
        }
        else if (deliveryType != Order.Pickup)
        {
            throw ApiException.BadRequest("Elige recoger en el rancho o envío.");
        }

        // El día es opcional: si no lo pide, el rancho lo pone al confirmar.
        var today = RanchClock.Today;
        var requested = request.RequestedDate;
        if (requested is { } day && (day < today || day > today.AddDays(MaxDaysAhead)))
        {
            throw ApiException.Unprocessable($"La fecha va de hoy al {today.AddDays(MaxDaysAhead):dd/MM/yyyy}.");
        }

        var order = new WebOrder
        {
            Folio = await NextFolioAsync(today, cancellationToken),
            CustomerName = name,
            Phone = phone,
            Email = email,
            DeliveryType = deliveryType,
            DeliveryCity = city,
            DeliveryAddress = address,
            RequestedDate = requested,
            TotalKg = totalKg,
            CustomerNotes = notes,
            Items = lines.Select(line => new Core.Entities.WebOrderItem { ProductId = line.ProductId, Quantity = line.Quantity, Pieces = line.Pieces }).ToList(),
        };
        db.WebOrders.Add(order);
        await db.SaveChangesAsync(cancellationToken);
        var created = await ToPublicAsync(await LoadAsync(order.Id, cancellationToken, tracking: false), cancellationToken);
        await notifier.CreatedAsync(EventFor(order), created);
        return created;
    }

    public async Task<PublicOrderStatus> GetPublicAsync(string folio, string? phone, CancellationToken cancellationToken) =>
        await ToPublicAsync(await FindPublicAsync(folio, phone, cancellationToken, tracking: false), cancellationToken);

    /// <summary>El cliente elige desde la página qué hacer cuando no alcanzaba.</summary>
    public async Task<PublicOrderStatus> ChoosePublicAsync(string folio, PublicChoiceRequest request, CancellationToken cancellationToken)
    {
        var order = await FindPublicAsync(folio, request.Phone, cancellationToken, tracking: true);
        await ApplyChoiceAsync(order, request.Choice, cancellationToken);
        return await ToPublicAsync(order, cancellationToken);
    }

    private async Task<WebOrder> FindPublicAsync(string folio, string? phone, CancellationToken cancellationToken, bool tracking)
    {
        var digits = Digits(phone ?? "");
        var query = db.WebOrders.Include(order => order.Items).ThenInclude(item => item.Product).AsQueryable();
        if (!tracking)
        {
            query = query.AsNoTracking();
        }

        var order = await query.FirstOrDefaultAsync(item => item.Folio == folio.Trim().ToUpper(), cancellationToken);
        if (order is null || digits.Length < 10 || !Digits(order.Phone).EndsWith(digits[^10..]))
        {
            throw ApiException.NotFound("No encontramos un pedido con ese folio y teléfono.");
        }

        return order;
    }

    // ------------------------------------------------------------------ Panel

    public async Task<IReadOnlyList<WebOrderDetail>> ListAsync(string? status, CancellationToken cancellationToken)
    {
        var query = db.WebOrders.AsNoTracking().Include(order => order.Items).ThenInclude(item => item.Product).AsQueryable();
        if (TextInput.Clean(status) is { } filter)
        {
            if (filter is not (WebOrder.Pending or WebOrder.Offered or WebOrder.Confirmed or WebOrder.Completed or WebOrder.Rejected or WebOrder.Cancelled))
            {
                throw ApiException.BadRequest("Estado no válido.");
            }

            query = query.Where(order => order.WebStatus == filter);
        }

        var orders = await query
            .OrderBy(order => order.WebStatus == WebOrder.Pending ? 0 : order.WebStatus == WebOrder.Offered ? 1 : order.WebStatus == WebOrder.Confirmed ? 2 : 3)
            .ThenBy(order => order.WebStatus == WebOrder.Confirmed ? order.ScheduledDate : null)
            .ThenByDescending(order => order.CreatedAt)
            .Take(200)
            .ToListAsync(cancellationToken);
        return await DetailsAsync(orders, cancellationToken);
    }

    public async Task<WebOrderDetail> GetAsync(int id, CancellationToken cancellationToken) =>
        await DetailAsync(await LoadAsync(id, cancellationToken, tracking: false), cancellationToken);

    public async Task<WebOrdersSummary> GetSummaryAsync(CancellationToken cancellationToken)
    {
        var today = RanchClock.Today;
        var rows = await db.WebOrders.AsNoTracking()
            .Where(order => order.WebStatus == WebOrder.Pending || order.WebStatus == WebOrder.Offered || order.WebStatus == WebOrder.Confirmed)
            .Select(order => new { order.WebStatus, order.ScheduledDate })
            .ToListAsync(cancellationToken);
        return new WebOrdersSummary(
            rows.Count(row => row.WebStatus == WebOrder.Pending),
            rows.Count(row => row.WebStatus == WebOrder.Confirmed),
            rows.Count(row => row.WebStatus == WebOrder.Confirmed && row.ScheduledDate <= today),
            rows.Count(row => row.WebStatus == WebOrder.Offered));
    }

    public async Task<WebOrderDetail> ConfirmAsync(int id, ConfirmWebOrderRequest request, CancellationToken cancellationToken)
    {
        var order = await LoadAsync(id, cancellationToken);
        if (order.WebStatus is not (WebOrder.Pending or WebOrder.Offered))
        {
            throw ApiException.Conflict("Solo se confirma un pedido recibido o con propuesta.");
        }

        var scheduled = ValidDate(request.ScheduledDate ?? order.RequestedDate ?? RanchClock.Today);
        SetShipping(order, request.ShippingCost);
        order.ResponseNotes = ValidNotes(request.ResponseNotes);
        ApplyWeights(order, request.Weights, required: false);
        await using (var transaction = await db.Database.BeginTransactionAsync(cancellationToken))
        {
            await ConfirmAndReserveAsync(order, scheduled, cancellationToken);
            await db.SaveChangesAsync(cancellationToken);
            await transaction.CommitAsync(cancellationToken);
        }

        await NotifyAsync(order, cancellationToken);
        return await DetailAsync(order, cancellationToken);
    }

    /// <summary>
    /// Anota lo que pesó la canasta pedida por pieza de un pedido confirmado. Si ya estaba apartada en un encargo,
    /// el encargo se ajusta al peso real. El cliente ve el precio en la página.
    /// </summary>
    public async Task<WebOrderDetail> WeighAsync(int id, WeighWebOrderRequest request, CancellationToken cancellationToken)
    {
        var order = await LoadAsync(id, cancellationToken);
        if (order.WebStatus != WebOrder.Confirmed)
        {
            throw ApiException.Conflict("El peso se anota al confirmar o en un pedido confirmado.");
        }

        if (!ActiveItems(order).Any(item => item.Pieces is not null))
        {
            throw ApiException.Conflict("Este pedido no lleva canasta por pieza.");
        }

        ApplyWeights(order, request.Weights, required: true, allowWeighed: true);
        await SyncReservationAsync(order, cancellationToken);
        await db.SaveChangesAsync(cancellationToken);
        await NotifyAsync(order, cancellationToken);
        return await DetailAsync(order, cancellationToken);
    }

    /// <summary>
    /// Pone el peso real a la canasta por pieza (todas las piezas del renglón juntas). Con required, cada renglón sin pesar
    /// debe traer su peso; allowWeighed permite corregir uno ya pesado.
    /// </summary>
    private static void ApplyWeights(WebOrder order, IReadOnlyList<WebOrderWeight>? weights, bool required, bool allowWeighed = false)
    {
        var byProduct = new Dictionary<int, decimal>();
        foreach (var weight in weights ?? [])
        {
            if (weight.Kg is null)
            {
                continue;
            }

            var item = ActiveItems(order).FirstOrDefault(line => line.ProductId == weight.ProductId && line.Pieces is not null)
                ?? throw ApiException.BadRequest("Solo se pesa la canasta pedida por pieza.");
            var pieces = item.Pieces!.Value;
            var kg = weight.Kg.Value;
            if (kg <= 0 || kg > pieces * 12m || decimal.Round(kg, 3) != kg)
            {
                throw ApiException.Unprocessable($"El peso de {pieces} {(pieces == 1 ? "pieza" : "piezas")} va de 0.001 a {pieces * 12m:0} kg con tres decimales como máximo.");
            }

            if (item.Weighed && !allowWeighed)
            {
                continue;
            }

            byProduct[item.ProductId] = kg;
        }

        foreach (var item in ActiveItems(order).Where(line => line.Pieces is not null))
        {
            if (byProduct.TryGetValue(item.ProductId, out var kg))
            {
                item.Quantity = kg;
                item.Weighed = true;
            }
            else if (required && !item.Weighed)
            {
                throw ApiException.BadRequest(item.Pieces == 1
                    ? $"Anota cuánto pesó la pieza de {item.Product.Name.ToLowerInvariant()} para cobrarla."
                    : $"Anota cuánto pesaron las {item.Pieces} piezas de {item.Product.Name.ToLowerInvariant()} para cobrarlas.");
            }
        }

        order.TotalKg = ActiveItems(order).Sum(item => ItemKg(item.Product, item.Quantity));
    }

    /// <summary>Si el pedido ya tiene encargo en ventas, lo vuelve a repartir con las cantidades actuales (p. ej. el peso real).</summary>
    private async Task SyncReservationAsync(WebOrder order, CancellationToken cancellationToken)
    {
        if (order.OrderId is not int orderId)
        {
            return;
        }

        var lines = await AllocateAsync(order, cancellationToken, throwIfShort: true, ownOrderId: orderId);
        await sales.UpdateOrderAsync(orderId, OrderRequest(order, lines!, order.ScheduledDate, null) with { OrderDate = null }, cancellationToken);
    }

    /// <summary>No alcanza: guarda lo que hay de cada queso y el día propuesto; el cliente elige en la página o por WhatsApp.</summary>
    public async Task<WebOrderDetail> OfferAsync(int id, OfferWebOrderRequest request, CancellationToken cancellationToken)
    {
        var order = await LoadAsync(id, cancellationToken);
        if (order.WebStatus is not (WebOrder.Pending or WebOrder.Offered))
        {
            throw ApiException.Conflict("Solo se proponen opciones a un pedido recibido.");
        }

        var offerDate = request.OfferDate ?? throw ApiException.BadRequest("Pon el día en que tendrás lo que falta.");
        ValidDate(offerDate);
        SetShipping(order, request.ShippingCost);
        order.ResponseNotes = ValidNotes(request.ResponseNotes);

        var available = await AvailableAsync(order, cancellationToken);
        var complete = true;
        foreach (var item in ActiveItems(order))
        {
            var (quantity, _) = Fit(item, available.GetValueOrDefault(item.ProductId));
            item.AvailableQuantity = quantity;
            complete &= quantity == item.Quantity;
        }

        if (complete)
        {
            throw ApiException.Conflict("Sí alcanza todo el pedido: confírmalo.");
        }

        order.OfferDate = offerDate;
        order.WebStatus = WebOrder.Offered;
        await db.SaveChangesAsync(cancellationToken);
        await NotifyAsync(order, cancellationToken);
        return await DetailAsync(order, cancellationToken);
    }

    /// <summary>El cliente contestó por WhatsApp o teléfono: se registra su elección desde el panel.</summary>
    public async Task<WebOrderDetail> ChooseAsync(int id, ChooseWebOrderRequest request, CancellationToken cancellationToken)
    {
        var order = await LoadAsync(id, cancellationToken);
        await ApplyChoiceAsync(order, request.Choice, cancellationToken);
        return await DetailAsync(order, cancellationToken);
    }

    /// <summary>
    /// «later»: todo para el día propuesto. «partial»: el pedido se ajusta a lo que hay ahora y se aparta para hoy.
    /// «split»: igual que «partial» y lo que falta va en un pedido complemento (folio con -R) para el día propuesto.
    /// Lo disponible se vuelve a contar al elegir, por si se vendió algo mientras tanto.
    /// </summary>
    private async Task ApplyChoiceAsync(WebOrder order, string? choice, CancellationToken cancellationToken)
    {
        // Todo o nada: el cliente, el encargo y el complemento se guardan juntos.
        await using (var transaction = await db.Database.BeginTransactionAsync(cancellationToken))
        {
            await ApplyChoiceCoreAsync(order, choice, cancellationToken);
            await transaction.CommitAsync(cancellationToken);
        }

        await NotifyAsync(order, cancellationToken);
        if (await db.WebOrders.Include(item => item.Items).ThenInclude(item => item.Product).FirstOrDefaultAsync(item => item.ParentId == order.Id, cancellationToken) is { } complement)
        {
            await NotifyAsync(complement, cancellationToken);
        }
    }

    private static WebOrderEvent EventFor(WebOrder order) => new(order.Id, order.Folio, order.WebStatus, order.CustomerName, order.TotalKg);

    /// <summary>Avisa al panel y al cliente que el pedido cambió.</summary>
    private async Task NotifyAsync(WebOrder order, CancellationToken cancellationToken) =>
        await notifier.ChangedAsync(EventFor(order), await ToPublicAsync(order, cancellationToken));

    private async Task ApplyChoiceCoreAsync(WebOrder order, string? choice, CancellationToken cancellationToken)
    {
        if (order.WebStatus != WebOrder.Offered)
        {
            throw ApiException.Conflict(order.WebStatus == WebOrder.Pending ? "El rancho aún no te propone opciones." : "Ese pedido ya tiene respuesta.");
        }

        choice = TextInput.Clean(choice)?.ToLowerInvariant();
        if (choice is not (WebOrder.ChoiceSplit or WebOrder.ChoiceLater or WebOrder.ChoicePartial))
        {
            throw ApiException.BadRequest("Elige una opción: lo que hay y el resto después, todo junto después o solo lo que hay.");
        }

        var offerDate = order.OfferDate!.Value;
        order.OfferChoice = choice;
        if (choice == WebOrder.ChoiceLater)
        {
            await ConfirmAndReserveAsync(order, offerDate < RanchClock.Today ? RanchClock.Today : offerDate, cancellationToken);
            await db.SaveChangesAsync(cancellationToken);
            return;
        }

        var available = await AvailableAsync(order, cancellationToken);
        var rest = new List<WebOrderItem>();
        var nowKg = 0m;
        foreach (var item in ActiveItems(order).ToList())
        {
            var (quantity, pieces) = Fit(item, available.GetValueOrDefault(item.ProductId));
            if (quantity < item.Quantity)
            {
                var restPieces = item.Pieces is short asked ? (short?)(asked - (pieces ?? 0)) : null;
                rest.Add(new WebOrderItem { ProductId = item.ProductId, Product = item.Product, Quantity = item.Quantity - quantity, Pieces = restPieces is > 0 ? restPieces : null });
            }

            nowKg += ItemKg(item.Product, quantity);
        }

        if (nowKg <= 0)
        {
            throw ApiException.Conflict($"Ya no hay queso disponible para entregarte ahora; elige «todo junto» para el {offerDate:dd/MM/yyyy}.");
        }

        order.OriginalKg = order.TotalKg;
        foreach (var item in ActiveItems(order).ToList())
        {
            var (quantity, pieces) = Fit(item, available.GetValueOrDefault(item.ProductId));
            if (quantity <= 0)
            {
                item.DeletedAt = DateTime.UtcNow;
                continue;
            }

            item.Quantity = quantity;
            item.Pieces = pieces;
        }

        order.TotalKg = nowKg;
        await ConfirmAndReserveAsync(order, RanchClock.Today, cancellationToken);
        await db.SaveChangesAsync(cancellationToken);

        if (choice == WebOrder.ChoiceSplit && rest.Count > 0)
        {
            var complement = new WebOrder
            {
                Folio = $"{order.Folio}-R",
                CustomerName = order.CustomerName,
                Phone = order.Phone,
                Email = order.Email,
                DeliveryType = order.DeliveryType,
                DeliveryCity = order.DeliveryCity,
                DeliveryAddress = order.DeliveryAddress,
                RequestedDate = offerDate,
                TotalKg = rest.Sum(item => ItemKg(item.Product, item.Quantity)),
                WebStatus = WebOrder.Confirmed,
                ScheduledDate = offerDate < RanchClock.Today ? RanchClock.Today : offerDate,
                ShippingCost = order.ShippingCost,
                CustomerNotes = order.CustomerNotes,
                CustomerId = order.CustomerId,
                OfferChoice = WebOrder.ChoiceSplit,
                ParentId = order.Id,
                Items = rest.Select(item => new WebOrderItem { ProductId = item.ProductId, Quantity = item.Quantity, Pieces = item.Pieces }).ToList(),
            };
            db.WebOrders.Add(complement);
            await db.SaveChangesAsync(cancellationToken);
        }
    }

    /// <summary>Confirma con su fecha y, si hay queso, lo aparta ya en un encargo de ventas; si no, se aparta al entregar.</summary>
    private async Task ConfirmAndReserveAsync(WebOrder order, DateOnly scheduled, CancellationToken cancellationToken)
    {
        order.CustomerId ??= await FindOrCreateCustomerAsync(order, cancellationToken);
        order.ScheduledDate = scheduled;
        order.WebStatus = WebOrder.Confirmed;
        var lines = await AllocateAsync(order, cancellationToken, throwIfShort: false);
        if (lines is not null)
        {
            var created = await sales.CreateWebOrderReservationAsync(OrderRequest(order, lines, scheduled, null), cancellationToken);
            order.OrderId = created.Id;
        }
    }

    private static DateOnly ValidDate(DateOnly date)
    {
        var today = RanchClock.Today;
        if (date < today || date > today.AddDays(MaxScheduleDays))
        {
            throw ApiException.Unprocessable($"La fecha va de hoy a {MaxScheduleDays} días.");
        }

        return date;
    }

    private static string? ValidNotes(string? value)
    {
        var notes = TextInput.Clean(value);
        if (notes?.Length > 255)
        {
            throw ApiException.BadRequest("El mensaje admite hasta 255 caracteres.");
        }

        return notes;
    }

    private static void SetShipping(WebOrder order, decimal? shippingCost)
    {
        if (order.DeliveryType == Order.HomeDelivery)
        {
            var cost = shippingCost ?? throw ApiException.BadRequest($"Pon el costo del envío a {order.DeliveryCity}.");
            if (cost < 0 || cost > 100_000 || !TextInput.HasTwoDecimalsAtMost(cost))
            {
                throw ApiException.Unprocessable("El costo del envío va de $0 a $100,000 con dos decimales como máximo.");
            }

            order.ShippingCost = cost;
        }
        else if (shippingCost is > 0)
        {
            throw ApiException.BadRequest("Un pedido para recoger no lleva envío.");
        }
    }

    public async Task<WebOrderDetail> CompleteAsync(int id, CompleteWebOrderRequest request, CancellationToken cancellationToken)
    {
        var order = await LoadAsync(id, cancellationToken);
        if (order.WebStatus != WebOrder.Confirmed)
        {
            throw ApiException.Conflict("Solo se concluye un pedido confirmado.");
        }

        var handoff = TextInput.Clean(request.Handoff)?.ToLowerInvariant();
        if (handoff is not (WebOrder.HandoffPickup or WebOrder.HandoffShipped))
        {
            throw ApiException.BadRequest("Indica si se dejó aquí o se envió.");
        }

        if (handoff == WebOrder.HandoffShipped && order.DeliveryType != Order.HomeDelivery)
        {
            throw ApiException.Unprocessable("Este pedido era para recoger; márcalo como «Se dejó aquí».");
        }

        // La canasta por pieza se cobra con su peso real.
        var hadPending = ActiveItems(order).Any(item => item.PendingWeight);
        ApplyWeights(order, request.Weights, required: true);
        if (hadPending)
        {
            await SyncReservationAsync(order, cancellationToken);
        }

        var deliveredOn = request.DeliveredOn ?? RanchClock.Today;
        if (order.OrderId is int orderId)
        {
            await sales.DeliverOrderAsync(orderId, new DeliverOrderRequest(deliveredOn, request.PaymentMethod), cancellationToken);
        }
        else
        {
            var lines = await AllocateAsync(order, cancellationToken, throwIfShort: true);
            var created = await sales.CreateOrderAsync(OrderRequest(order, lines!, null, new DeliverNowRequest(request.PaymentMethod)) with { OrderDate = deliveredOn }, cancellationToken);
            order.OrderId = created.Id;
        }

        order.Handoff = handoff;
        order.WebStatus = WebOrder.Completed;
        await db.SaveChangesAsync(cancellationToken);
        await NotifyAsync(order, cancellationToken);
        return await DetailAsync(order, cancellationToken);
    }

    public async Task<WebOrderDetail> RejectAsync(int id, RejectWebOrderRequest request, CancellationToken cancellationToken)
    {
        var order = await LoadAsync(id, cancellationToken);
        if (order.WebStatus is not (WebOrder.Pending or WebOrder.Offered))
        {
            throw ApiException.Conflict("Solo se rechaza un pedido recibido; uno confirmado se cancela.");
        }

        order.ResponseNotes = TextInput.Clean(request.ResponseNotes) ?? throw ApiException.BadRequest("Escribe el motivo para el cliente.");
        if (order.ResponseNotes.Length > 255)
        {
            throw ApiException.BadRequest("El motivo admite hasta 255 caracteres.");
        }

        order.WebStatus = WebOrder.Rejected;
        await db.SaveChangesAsync(cancellationToken);
        await NotifyAsync(order, cancellationToken);
        return await DetailAsync(order, cancellationToken);
    }

    public async Task<WebOrderDetail> CancelAsync(int id, RejectWebOrderRequest request, CancellationToken cancellationToken)
    {
        var order = await LoadAsync(id, cancellationToken);
        if (order.WebStatus is not (WebOrder.Pending or WebOrder.Offered or WebOrder.Confirmed))
        {
            throw ApiException.Conflict("Ese pedido ya está cerrado.");
        }

        if (order.OrderId is int orderId)
        {
            await sales.CancelOrderAsync(orderId, cancellationToken);
        }

        order.ResponseNotes = TextInput.Clean(request.ResponseNotes) ?? order.ResponseNotes;
        order.WebStatus = WebOrder.Cancelled;
        await db.SaveChangesAsync(cancellationToken);
        await NotifyAsync(order, cancellationToken);
        return await DetailAsync(order, cancellationToken);
    }

    // ------------------------------------------------------------------ Apoyo

    private sealed record ValidLine(int ProductId, string Sku, decimal Quantity, decimal Kg, short? Pieces);

    private async Task<List<ValidLine>> ValidateLinesAsync(IReadOnlyList<PublicOrderLine>? items, CancellationToken cancellationToken)
    {
        var requested = (items ?? []).Where(item => item.Sku is not null || item.Quantity is not null || item.Pieces is not null).ToList();
        if (requested.Count == 0)
        {
            throw ApiException.BadRequest("Agrega al menos un queso al pedido.");
        }

        var products = await db.Products.AsNoTracking().Where(product => CheeseSkus.Contains(product.Sku))
            .ToDictionaryAsync(product => product.Sku, cancellationToken);
        var result = new List<ValidLine>();
        foreach (var group in requested.GroupBy(item => (item.Sku ?? "").Trim().ToUpperInvariant()))
        {
            var product = products.GetValueOrDefault(group.Key) ?? throw ApiException.BadRequest("Desde la página solo se piden quesos; el ganado se cotiza aparte.");
            // La canasta se puede pedir por piezas (de unos 5 kg): se guardan las piezas y sus kg aproximados.
            short? pieces = null;
            if (group.Any(item => item.Pieces is not null))
            {
                if (product.SaleUnit != Product.UnitKg)
                {
                    throw ApiException.BadRequest($"{product.Name} se pide en piezas con «quantity».");
                }

                if (group.Any(item => item.Pieces is < 1 or > 60 || item.Quantity is not null))
                {
                    throw ApiException.BadRequest($"Indica de 1 a 60 piezas de {product.Name}, o los kilos, no ambos.");
                }

                pieces = (short)group.Sum(item => item.Pieces!.Value);
            }

            var quantity = pieces is { } count ? count * CanastaPieceKg : group.Sum(item => item.Quantity ?? 0);
            if (quantity <= 0 || (pieces is null && group.Any(item => item.Quantity is null or <= 0)))
            {
                throw ApiException.BadRequest($"Indica cuánto quieres de {product.Name}.");
            }

            if (product.SaleUnit == Product.UnitPiece && quantity != decimal.Truncate(quantity))
            {
                throw ApiException.BadRequest($"{product.Name} se pide en piezas enteras.");
            }

            if (decimal.Round(quantity, 3) != quantity)
            {
                throw ApiException.BadRequest($"La cantidad de {product.Name} admite hasta 3 decimales.");
            }

            var kg = product.SaleUnit == Product.UnitKg ? quantity : quantity * (product.PieceWeightKg ?? 1m);
            result.Add(new ValidLine(product.Id, product.Sku, quantity, kg, pieces));
        }

        return result;
    }

    /// <summary>Reparte lo pedido entre las existencias, de lo más viejo a lo más nuevo. Null si no alcanza.</summary>
    private async Task<List<OrderLineRequest>?> AllocateAsync(WebOrder order, CancellationToken cancellationToken, bool throwIfShort, int? ownOrderId = null)
    {
        var productIds = ActiveItems(order).Select(item => item.ProductId).ToList();
        var stock = await db.CheeseStock.AsNoTracking()
            .Where(item => productIds.Contains(item.ProductId))
            .OrderBy(item => item.EntryDate).ThenBy(item => item.Code)
            .ToListAsync(cancellationToken);
        // Al reacomodar un encargo, lo que ese mismo encargo ya apartaba vuelve a contar como disponible.
        if (ownOrderId is int own)
        {
            var reserved = await db.OrderItems.AsNoTracking()
                .Where(item => item.OrderId == own && (item.CheeseBatchOutputId != null || item.CheesePurchaseId != null))
                .Select(item => new { item.CheeseBatchOutputId, item.CheesePurchaseId, item.Quantity })
                .ToListAsync(cancellationToken);
            foreach (var entry in stock)
            {
                entry.Available += reserved
                    .Where(item => entry.Source == CheeseStock.FromBatch ? item.CheeseBatchOutputId == entry.SourceId : item.CheesePurchaseId == entry.SourceId)
                    .Sum(item => item.Quantity);
            }
        }

        stock = stock.Where(item => item.Available > 0).ToList();
        var prices = await db.Products.AsNoTracking().Where(product => productIds.Contains(product.Id))
            .ToDictionaryAsync(product => product.Id, cancellationToken);
        var lines = new List<OrderLineRequest>();
        foreach (var item in ActiveItems(order))
        {
            var pending = item.Quantity;
            foreach (var entry in stock.Where(entry => entry.ProductId == item.ProductId))
            {
                if (pending <= 0)
                {
                    break;
                }

                var take = Math.Min(pending, entry.Available);
                // Las piezas de canasta van con el renglón que las cubre completas.
                var pieces = item.Pieces is not null && take == item.Quantity ? item.Pieces : null;
                lines.Add(new OrderLineRequest("cheese", entry.Source, entry.SourceId, take, prices[item.ProductId].UnitPrice, pieces));
                pending -= take;
            }

            if (pending > 0)
            {
                if (throwIfShort)
                {
                    var product = prices[item.ProductId];
                    throw ApiException.Conflict($"No alcanza {product.Name}: faltan {(product.SaleUnit == Product.UnitKg ? Kg(pending) : $"{pending:0} piezas")}. Registra la tanda o compra antes de entregar.");
                }

                return null;
            }
        }

        return lines;
    }

    private static IEnumerable<WebOrderItem> ActiveItems(WebOrder order) => order.Items.Where(item => item.DeletedAt == null);

    private static decimal ItemKg(Product product, decimal quantity) =>
        product.SaleUnit == Product.UnitKg ? quantity : quantity * (product.PieceWeightKg ?? 1m);

    /// <summary>Existencia disponible por producto (kg de canasta, piezas de panela y asadero).</summary>
    private async Task<Dictionary<int, decimal>> AvailableAsync(WebOrder order, CancellationToken cancellationToken) =>
        await AvailableAsync(ActiveItems(order).Select(item => item.ProductId).Distinct().ToList(), cancellationToken);

    private async Task<Dictionary<int, decimal>> AvailableAsync(IReadOnlyCollection<int> productIds, CancellationToken cancellationToken)
    {
        var rows = await db.CheeseStock.AsNoTracking()
            .Where(item => productIds.Contains(item.ProductId) && item.Available > 0)
            .Select(item => new { item.ProductId, item.Available })
            .ToListAsync(cancellationToken);
        return rows.GroupBy(row => row.ProductId).ToDictionary(group => group.Key, group => group.Sum(row => row.Available));
    }

    /// <summary>Cuánto de un renglón cabe en lo disponible: piezas enteras de panela y asadero, y la canasta por piezas en piezas de unos 5 kg.</summary>
    private static (decimal Quantity, short? Pieces) Fit(WebOrderItem item, decimal available)
    {
        if (available >= item.Quantity)
        {
            return (item.Quantity, item.Pieces);
        }

        if (item.Pieces is not null)
        {
            var pieces = (short)Math.Floor(available / CanastaPieceKg);
            return pieces > 0 ? (pieces * CanastaPieceKg, pieces) : (0m, null);
        }

        var quantity = item.Product.SaleUnit == Product.UnitPiece ? decimal.Floor(available) : decimal.Round(available, 3, MidpointRounding.ToZero);
        return (Math.Max(0m, quantity), null);
    }

    private static SaveOrderRequest OrderRequest(WebOrder order, IReadOnlyList<OrderLineRequest> lines, DateOnly? scheduled, DeliverNowRequest? deliverNow)
    {
        var shipping = order.DeliveryType == Order.HomeDelivery ? $"; envío a {order.DeliveryCity} ${order.ShippingCost:0.##}" : "";
        return new SaveOrderRequest(
            order.CustomerId,
            RanchClock.Today,
            deliverNow is null ? scheduled : null,
            order.DeliveryType,
            order.DeliveryType == Order.HomeDelivery ? $"{order.DeliveryCity}: {order.DeliveryAddress}" : null,
            $"Pedido web {order.Folio}{shipping}",
            lines,
            deliverNow);
    }

    private async Task<int> FindOrCreateCustomerAsync(WebOrder order, CancellationToken cancellationToken)
    {
        var digits = Digits(order.Phone);
        var candidates = await db.Customers.AsNoTracking().Where(customer => customer.Phone != null)
            .Select(customer => new { customer.Id, customer.Phone }).ToListAsync(cancellationToken);
        var match = candidates.FirstOrDefault(customer => Digits(customer.Phone!).EndsWith(digits[^10..]));
        if (match is not null)
        {
            return match.Id;
        }

        var customer = new Customer
        {
            CustomerTypeId = ParticularCustomerType,
            LegalName = order.CustomerName,
            Phone = order.Phone.Length > 20 ? order.Phone[..20] : order.Phone,
            Email = order.Email,
            Address = order.DeliveryType == Order.HomeDelivery ? $"{order.DeliveryCity}: {order.DeliveryAddress}" : null,
        };
        db.Customers.Add(customer);
        await db.SaveChangesAsync(cancellationToken);
        return customer.Id;
    }

    private async Task<WebOrder> LoadAsync(int id, CancellationToken cancellationToken, bool tracking = true)
    {
        var query = db.WebOrders.Include(order => order.Items).ThenInclude(item => item.Product).AsQueryable();
        if (!tracking)
        {
            query = query.AsNoTracking();
        }

        return await query.FirstOrDefaultAsync(order => order.Id == id, cancellationToken)
            ?? throw ApiException.NotFound("El pedido web no existe.");
    }

    private async Task<string> NextFolioAsync(DateOnly day, CancellationToken cancellationToken)
    {
        var prefix = $"SC-{day:yyMMdd}-";
        // Los complementos (folio con -R) no cuentan para el consecutivo.
        var count = await db.WebOrders.IgnoreQueryFilters().CountAsync(order => order.Folio.StartsWith(prefix) && order.Folio.Length == prefix.Length + 3, cancellationToken);
        return $"{prefix}{count + 1:000}";
    }

    private static string StatusLabel(WebOrder order) => order.WebStatus switch
    {
        WebOrder.Pending => "Recibido, por confirmar",
        WebOrder.Offered => "No alcanza: elige una opción",
        WebOrder.Confirmed => "Confirmado y apartado",
        WebOrder.Completed => order.Handoff == WebOrder.HandoffShipped ? "Enviado" : "Entregado",
        WebOrder.Rejected => "No se pudo surtir",
        _ => "Cancelado",
    };

    private async Task<(string? Parent, string? FollowUp)> RelatedFoliosAsync(WebOrder order, CancellationToken cancellationToken)
    {
        var parent = order.ParentId is int parentId
            ? await db.WebOrders.AsNoTracking().Where(item => item.Id == parentId).Select(item => item.Folio).FirstOrDefaultAsync(cancellationToken)
            : null;
        var followUp = await db.WebOrders.AsNoTracking().Where(item => item.ParentId == order.Id).Select(item => item.Folio).FirstOrDefaultAsync(cancellationToken);
        return (parent, followUp);
    }

    private async Task<PublicOrderStatus> ToPublicAsync(WebOrder order, CancellationToken cancellationToken)
    {
        var (parent, followUp) = await RelatedFoliosAsync(order, cancellationToken);
        var items = ActiveItems(order).ToList();
        var availableKg = order.WebStatus == WebOrder.Offered ? items.Sum(item => ItemKg(item.Product, item.AvailableQuantity ?? 0)) : (decimal?)null;
        var lines = items.Select(item => new PublicOrderLineStatus(item.Product.Name, item.Product.SaleUnit, item.Quantity, ItemKg(item.Product, item.Quantity), item.Pieces,
            order.WebStatus == WebOrder.Offered ? item.AvailableQuantity : null,
            order.WebStatus == WebOrder.Offered ? ItemKg(item.Product, item.AvailableQuantity ?? 0) : null,
            item.Product.UnitPrice,
            item.PendingWeight || item.Product.UnitPrice is null ? null : decimal.Round(item.Quantity * item.Product.UnitPrice.Value, 2),
            item.PendingWeight)).ToList();
        var pendingWeight = lines.Any(line => line.PendingWeight);
        decimal? total = pendingWeight || lines.Any(line => line.Total is null) ? null : lines.Sum(line => line.Total!.Value) + (order.ShippingCost ?? 0);
        var confirmed = order.DeliveryType == Order.HomeDelivery
            ? $"Confirmado para el {order.ScheduledDate:dd/MM/yyyy}, envío a {order.DeliveryCity} con costo de ${order.ShippingCost:0.##}."
            : $"Confirmado y apartado: pásalo a recoger a Castaños el {order.ScheduledDate:dd/MM/yyyy}.";
        if (order.OriginalKg is { } original && order.WebStatus == WebOrder.Confirmed)
        {
            confirmed += $" Se ajustó a lo que había: {Kg(order.TotalKg)} de {Kg(original)}.";
        }

        if (followUp is not null)
        {
            confirmed += $" Lo que falta va con el folio {followUp} para el {order.OfferDate:dd/MM/yyyy}.";
        }

        if (parent is not null)
        {
            confirmed += $" Es lo que faltaba de tu pedido {parent}.";
        }

        confirmed += pendingWeight
            ? " El precio de la canasta por pieza se decide al pesarla: te avisamos cuánto pesó y cuánto cuesta."
            : total is { } amount ? $" Total: ${amount:#,0.00}." : "";

        var message = order.WebStatus switch
        {
            WebOrder.Pending => order.RequestedDate is { } day
                ? $"Recibimos tu pedido para el {day:dd/MM/yyyy}. Te confirmamos por teléfono o WhatsApp.{(pendingWeight ? " La canasta por pieza se cobra según lo que pese." : "")}"
                : $"Recibimos tu pedido. Te confirmamos por teléfono o WhatsApp.{(pendingWeight ? " La canasta por pieza se cobra según lo que pese." : "")}",
            WebOrder.Offered => $"Por ahora no nos alcanza para todo: tenemos {Kg(availableKg ?? 0)} de {Kg(order.TotalKg)}. Elige si quieres lo que hay ahora y el resto el {order.OfferDate:dd/MM/yyyy}, todo junto el {order.OfferDate:dd/MM/yyyy} o solo lo que hay.",
            WebOrder.Confirmed => confirmed,
            WebOrder.Completed => order.Handoff == WebOrder.HandoffShipped ? "Tu pedido se envió. ¡Gracias!" : "Tu pedido se entregó. ¡Gracias!",
            WebOrder.Rejected => "No pudimos surtir tu pedido.",
            _ => "El pedido se canceló.",
        };
        return new PublicOrderStatus(order.Folio, order.WebStatus, StatusLabel(order), order.TotalKg, order.DeliveryType, order.DeliveryCity,
            order.RequestedDate, order.ScheduledDate, order.ShippingCost, order.ResponseNotes, message, lines,
            order.OfferDate, availableKg, order.OfferChoice, order.OriginalKg, followUp, parent, total, pendingWeight);
    }

    private async Task<WebOrderDetail> DetailAsync(WebOrder order, CancellationToken cancellationToken) =>
        (await DetailsAsync([order], cancellationToken))[0];

    /// <summary>Detalles con la existencia actual (para ver si alcanza) y los folios del pedido original o su complemento.</summary>
    private async Task<IReadOnlyList<WebOrderDetail>> DetailsAsync(IReadOnlyList<WebOrder> orders, CancellationToken cancellationToken)
    {
        var open = orders.Where(order => order.WebStatus is WebOrder.Pending or WebOrder.Offered).ToList();
        var stock = open.Count == 0
            ? []
            : await AvailableAsync(open.SelectMany(ActiveItems).Select(item => item.ProductId).Distinct().ToList(), cancellationToken);
        var ids = orders.Select(order => order.Id).ToList();
        var parentIds = orders.Where(order => order.ParentId is not null).Select(order => order.ParentId!.Value).ToList();
        var related = await db.WebOrders.AsNoTracking()
            .Where(item => (item.ParentId != null && ids.Contains(item.ParentId.Value)) || parentIds.Contains(item.Id))
            .Select(item => new { item.Id, item.Folio, item.ParentId })
            .ToListAsync(cancellationToken);
        return orders.Select(order =>
        {
            var isOpen = order.WebStatus is WebOrder.Pending or WebOrder.Offered;
            var lines = ActiveItems(order).Select(item => new WebOrderLine(item.ProductId, item.Product.Sku, item.Product.Name, item.Product.SaleUnit, item.Quantity,
                    ItemKg(item.Product, item.Quantity), item.Product.UnitPrice, decimal.Round(item.Quantity * (item.Product.UnitPrice ?? 0), 2), item.Pieces,
                    isOpen ? stock.GetValueOrDefault(item.ProductId) : null, order.WebStatus == WebOrder.Offered ? item.AvailableQuantity : null, item.PendingWeight))
                .ToList();
            var parent = related.FirstOrDefault(item => item.Id == order.ParentId)?.Folio;
            var followUp = related.FirstOrDefault(item => item.ParentId == order.Id)?.Folio;
            var isShort = order.WebStatus == WebOrder.Pending && lines.Any(line => (line.Available ?? 0) < line.Quantity);
            return new WebOrderDetail(order.Id, order.Folio, order.CreatedAt, order.CustomerName, order.Phone, order.Email, order.DeliveryType, order.DeliveryCity,
                order.DeliveryAddress, order.RequestedDate, order.TotalKg, lines.Sum(line => line.Total) + (order.ShippingCost ?? 0), order.WebStatus,
                order.ScheduledDate, order.ShippingCost, order.Handoff, order.CustomerNotes, order.ResponseNotes, order.CustomerId, order.OrderId, lines,
                order.OfferDate, order.OfferChoice, order.OriginalKg, parent, followUp, isShort, lines.Any(line => line.PendingWeight));
        }).ToList();
    }

    private static string Digits(string value) => new(value.Where(char.IsDigit).ToArray());

    private static string Kg(decimal value) => $"{value:0.###} kg";
}
