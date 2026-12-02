using System.Text.RegularExpressions;
using Microsoft.EntityFrameworkCore;
using TecNM.Api.Core;
using TecNM.Api.Core.Entities;
using TecNM.Api.Core.Errors;
using TecNM.Api.Data;
using TecNM.Api.Modules.Sales;

namespace TecNM.Api.Modules.WebOrders;

/// <summary>
/// Pedidos de queso desde la página. Reglas por kilos (canasta en kg, panela 1 kg y asadero 0.5 kg por pieza):
/// hasta 4 kg se confirma y se aparta para el día; de más de 4 y hasta 10 kg el cliente pide una fecha de hoy a
/// 2 días y espera confirmación; con más de 10 kg el rancho pone la fecha. Envío solo a Monclova o Frontera,
/// con más de 6 kg y costo cotizado aparte. Al confirmar se aparta el queso si lo hay; al concluir queda la venta.
/// </summary>
public sealed partial class WebOrdersService(TecNMDbContext db, SalesService sales)
{
    public const decimal ImmediateMaxKg = 4m;
    public const decimal DateMaxKg = 10m;
    public const int MaxDaysAhead = 2;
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
        return new PublicOrderRules(ImmediateMaxKg, DateMaxKg, MaxDaysAhead, DeliveryMinKg, DeliveryCities, products);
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

        DateOnly? requested = null;
        var today = RanchClock.Today;
        if (totalKg > ImmediateMaxKg && totalKg <= DateMaxKg)
        {
            requested = request.RequestedDate ?? throw ApiException.BadRequest($"Con más de {ImmediateMaxKg:0} kg elige para qué día lo quieres (de hoy a {MaxDaysAhead} días).");
            if (requested < today || requested > today.AddDays(MaxDaysAhead))
            {
                throw ApiException.Unprocessable($"La fecha va de hoy al {today.AddDays(MaxDaysAhead):dd/MM/yyyy}.");
            }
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
        return ToPublic(order);
    }

    public async Task<PublicOrderStatus> GetPublicAsync(string folio, string? phone, CancellationToken cancellationToken)
    {
        var digits = Digits(phone ?? "");
        var order = await db.WebOrders.AsNoTracking().FirstOrDefaultAsync(item => item.Folio == folio.Trim().ToUpper(), cancellationToken);
        if (order is null || digits.Length < 10 || !Digits(order.Phone).EndsWith(digits[^10..]))
        {
            throw ApiException.NotFound("No encontramos un pedido con ese folio y teléfono.");
        }

        return ToPublic(order);
    }

    // ------------------------------------------------------------------ Panel

    public async Task<IReadOnlyList<WebOrderDetail>> ListAsync(string? status, CancellationToken cancellationToken)
    {
        var query = db.WebOrders.AsNoTracking().Include(order => order.Items).ThenInclude(item => item.Product).AsQueryable();
        if (TextInput.Clean(status) is { } filter)
        {
            if (filter is not (WebOrder.Pending or WebOrder.Confirmed or WebOrder.Completed or WebOrder.Rejected or WebOrder.Cancelled))
            {
                throw ApiException.BadRequest("Estado no válido.");
            }

            query = query.Where(order => order.WebStatus == filter);
        }

        var orders = await query
            .OrderBy(order => order.WebStatus == WebOrder.Pending ? 0 : order.WebStatus == WebOrder.Confirmed ? 1 : 2)
            .ThenBy(order => order.WebStatus == WebOrder.Confirmed ? order.ScheduledDate : null)
            .ThenByDescending(order => order.CreatedAt)
            .Take(200)
            .ToListAsync(cancellationToken);
        return orders.Select(ToDetail).ToList();
    }

    public async Task<WebOrderDetail> GetAsync(int id, CancellationToken cancellationToken) =>
        ToDetail(await LoadAsync(id, cancellationToken, tracking: false));

    public async Task<WebOrdersSummary> GetSummaryAsync(CancellationToken cancellationToken)
    {
        var today = RanchClock.Today;
        var rows = await db.WebOrders.AsNoTracking()
            .Where(order => order.WebStatus == WebOrder.Pending || order.WebStatus == WebOrder.Confirmed)
            .Select(order => new { order.WebStatus, order.ScheduledDate })
            .ToListAsync(cancellationToken);
        return new WebOrdersSummary(
            rows.Count(row => row.WebStatus == WebOrder.Pending),
            rows.Count(row => row.WebStatus == WebOrder.Confirmed),
            rows.Count(row => row.WebStatus == WebOrder.Confirmed && row.ScheduledDate <= today));
    }

    public async Task<WebOrderDetail> ConfirmAsync(int id, ConfirmWebOrderRequest request, CancellationToken cancellationToken)
    {
        var order = await LoadAsync(id, cancellationToken);
        if (order.WebStatus != WebOrder.Pending)
        {
            throw ApiException.Conflict("Solo se confirma un pedido recibido.");
        }

        var today = RanchClock.Today;
        var scheduled = request.ScheduledDate
            ?? (order.TotalKg <= ImmediateMaxKg ? today : order.RequestedDate)
            ?? throw ApiException.BadRequest($"Con más de {DateMaxKg:0} kg pon la fecha en que quedará el pedido.");
        if (scheduled < today || scheduled > today.AddDays(60))
        {
            throw ApiException.Unprocessable("La fecha va de hoy a 60 días.");
        }

        if (order.DeliveryType == Order.HomeDelivery)
        {
            var cost = request.ShippingCost ?? throw ApiException.BadRequest($"Pon el costo del envío a {order.DeliveryCity}.");
            if (cost < 0 || cost > 100_000 || !TextInput.HasTwoDecimalsAtMost(cost))
            {
                throw ApiException.Unprocessable("El costo del envío va de $0 a $100,000 con dos decimales como máximo.");
            }

            order.ShippingCost = cost;
        }
        else if (request.ShippingCost is > 0)
        {
            throw ApiException.BadRequest("Un pedido para recoger no lleva envío.");
        }

        var notes = TextInput.Clean(request.ResponseNotes);
        if (notes?.Length > 255)
        {
            throw ApiException.BadRequest("El mensaje admite hasta 255 caracteres.");
        }

        order.CustomerId ??= await FindOrCreateCustomerAsync(order, cancellationToken);
        order.ScheduledDate = scheduled;
        order.ResponseNotes = notes;
        order.WebStatus = WebOrder.Confirmed;

        // Si hay queso, se aparta ya en un encargo; si no, se aparta al entregar.
        var lines = await AllocateAsync(order, cancellationToken, throwIfShort: false);
        if (lines is not null)
        {
            var created = await sales.CreateOrderAsync(OrderRequest(order, lines, scheduled, null), cancellationToken);
            order.OrderId = created.Id;
        }

        await db.SaveChangesAsync(cancellationToken);
        return ToDetail(order);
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
        return ToDetail(order);
    }

    public async Task<WebOrderDetail> RejectAsync(int id, RejectWebOrderRequest request, CancellationToken cancellationToken)
    {
        var order = await LoadAsync(id, cancellationToken);
        if (order.WebStatus != WebOrder.Pending)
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
        return ToDetail(order);
    }

    public async Task<WebOrderDetail> CancelAsync(int id, RejectWebOrderRequest request, CancellationToken cancellationToken)
    {
        var order = await LoadAsync(id, cancellationToken);
        if (order.WebStatus is not (WebOrder.Pending or WebOrder.Confirmed))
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
        return ToDetail(order);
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
    private async Task<List<OrderLineRequest>?> AllocateAsync(WebOrder order, CancellationToken cancellationToken, bool throwIfShort)
    {
        var productIds = order.Items.Select(item => item.ProductId).ToList();
        var stock = await db.CheeseStock.AsNoTracking()
            .Where(item => productIds.Contains(item.ProductId) && item.Available > 0)
            .OrderBy(item => item.EntryDate).ThenBy(item => item.Code)
            .ToListAsync(cancellationToken);
        var prices = await db.Products.AsNoTracking().Where(product => productIds.Contains(product.Id))
            .ToDictionaryAsync(product => product.Id, cancellationToken);
        var lines = new List<OrderLineRequest>();
        foreach (var item in order.Items)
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
        var count = await db.WebOrders.IgnoreQueryFilters().CountAsync(order => order.Folio.StartsWith(prefix), cancellationToken);
        return $"{prefix}{count + 1:000}";
    }

    public static string RuleFor(decimal totalKg) =>
        totalKg <= ImmediateMaxKg ? "Hasta 4 kg: confirmar y apartar para hoy"
        : totalKg <= DateMaxKg ? "De 4 a 10 kg: el cliente pidió fecha; confirmar"
        : "Más de 10 kg: el rancho pone la fecha";

    private static string StatusLabel(WebOrder order) => order.WebStatus switch
    {
        WebOrder.Pending => "Recibido, por confirmar",
        WebOrder.Confirmed => "Confirmado y apartado",
        WebOrder.Completed => order.Handoff == WebOrder.HandoffShipped ? "Enviado" : "Entregado",
        WebOrder.Rejected => "No se pudo surtir",
        _ => "Cancelado",
    };

    private static PublicOrderStatus ToPublic(WebOrder order)
    {
        var message = order.WebStatus switch
        {
            WebOrder.Pending when order.TotalKg <= ImmediateMaxKg => "Recibimos tu pedido. Te confirmamos por teléfono si hay queso para apartártelo hoy.",
            WebOrder.Pending when order.TotalKg <= DateMaxKg => $"Recibimos tu pedido para el {order.RequestedDate:dd/MM/yyyy}. Espera nuestra confirmación.",
            WebOrder.Pending => "Recibimos tu pedido. Por ser más de 10 kg te diremos para qué día puede quedar.",
            WebOrder.Confirmed => order.DeliveryType == Order.HomeDelivery
                ? $"Confirmado para el {order.ScheduledDate:dd/MM/yyyy}, envío a {order.DeliveryCity} con costo de ${order.ShippingCost:0.##}."
                : $"Confirmado y apartado: pásalo a recoger a Castaños el {order.ScheduledDate:dd/MM/yyyy}.",
            WebOrder.Completed => order.Handoff == WebOrder.HandoffShipped ? "Tu pedido se envió. ¡Gracias!" : "Tu pedido se entregó. ¡Gracias!",
            WebOrder.Rejected => "No pudimos surtir tu pedido.",
            _ => "El pedido se canceló.",
        };
        return new PublicOrderStatus(order.Folio, order.WebStatus, StatusLabel(order), order.TotalKg, order.DeliveryType, order.DeliveryCity,
            order.RequestedDate, order.ScheduledDate, order.ShippingCost, order.ResponseNotes, message);
    }

    private static WebOrderDetail ToDetail(WebOrder order)
    {
        var lines = order.Items.Select(item =>
            {
                var kg = item.Product.SaleUnit == Product.UnitKg ? item.Quantity : item.Quantity * (item.Product.PieceWeightKg ?? 1m);
                return new WebOrderLine(item.ProductId, item.Product.Sku, item.Product.Name, item.Product.SaleUnit, item.Quantity, kg, item.Product.UnitPrice,
                    decimal.Round(item.Quantity * (item.Product.UnitPrice ?? 0), 2), item.Pieces);
            })
            .ToList();
        return new WebOrderDetail(order.Id, order.Folio, order.CreatedAt, order.CustomerName, order.Phone, order.Email, order.DeliveryType, order.DeliveryCity,
            order.DeliveryAddress, order.RequestedDate, order.TotalKg, lines.Sum(line => line.Total) + (order.ShippingCost ?? 0), order.WebStatus, RuleFor(order.TotalKg),
            order.ScheduledDate, order.ShippingCost, order.Handoff, order.CustomerNotes, order.ResponseNotes, order.CustomerId, order.OrderId, lines);
    }

    private static string Digits(string value) => new(value.Where(char.IsDigit).ToArray());

    private static string Kg(decimal value) => $"{value:0.###} kg";
}
