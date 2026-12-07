using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.RateLimiting;
using TecNM.Api.Core.Security;

namespace TecNM.Api.Modules.WebOrders;

/// <summary>Lo que usa la página pública, sin sesión: reglas, enviar un pedido y consultarlo con folio y teléfono.</summary>
[ApiController]
[AllowAnonymous]
[Route("api/public/cheese-orders")]
public sealed class PublicWebOrdersController(WebOrdersService webOrders) : ControllerBase
{
    public const string RateLimitPolicy = "public-orders";

    [HttpGet("rules")]
    public Task<PublicOrderRules> GetRules(CancellationToken cancellationToken) => webOrders.GetRulesAsync(cancellationToken);

    [EnableRateLimiting(RateLimitPolicy)]
    [HttpPost]
    public async Task<ActionResult<PublicOrderStatus>> Create(PublicOrderRequest request, CancellationToken cancellationToken) =>
        StatusCode(StatusCodes.Status201Created, await webOrders.CreatePublicAsync(request, cancellationToken));

    [EnableRateLimiting(RateLimitPolicy)]
    [HttpGet("{folio}")]
    public Task<PublicOrderStatus> Get(string folio, [FromQuery] string? phone, CancellationToken cancellationToken) =>
        webOrders.GetPublicAsync(folio, phone, cancellationToken);

    /// <summary>Cuando no alcanzaba: el cliente elige con su folio y teléfono.</summary>
    [EnableRateLimiting(RateLimitPolicy)]
    [HttpPost("{folio}/choice")]
    public Task<PublicOrderStatus> Choose(string folio, PublicChoiceRequest request, CancellationToken cancellationToken) =>
        webOrders.ChoosePublicAsync(folio, request, cancellationToken);
}

/// <summary>Bandeja del panel para confirmar, concluir, rechazar o cancelar los pedidos de la página.</summary>
[ApiController]
[Route("api/web-orders")]
public sealed class WebOrdersController(WebOrdersService webOrders) : ControllerBase
{
    [RequirePermission(Permissions.SalesCheese)]
    [HttpGet]
    public Task<IReadOnlyList<WebOrderDetail>> List([FromQuery] string? status, CancellationToken cancellationToken) =>
        webOrders.ListAsync(status, cancellationToken);

    [RequirePermission(Permissions.SalesCheese)]
    [HttpGet("summary")]
    public Task<WebOrdersSummary> Summary(CancellationToken cancellationToken) => webOrders.GetSummaryAsync(cancellationToken);

    [RequirePermission(Permissions.SalesCheese)]
    [HttpGet("{id:int}")]
    public Task<WebOrderDetail> Get(int id, CancellationToken cancellationToken) => webOrders.GetAsync(id, cancellationToken);

    [RequirePermission(Permissions.SalesCheese)]
    [HttpPost("{id:int}/confirm")]
    public Task<WebOrderDetail> Confirm(int id, ConfirmWebOrderRequest request, CancellationToken cancellationToken) =>
        webOrders.ConfirmAsync(id, request, cancellationToken);

    /// <summary>Anota lo que pesó la canasta pedida por pieza (pedido confirmado); el cliente ve el precio.</summary>
    [RequirePermission(Permissions.SalesCheese)]
    [HttpPost("{id:int}/weights")]
    public Task<WebOrderDetail> Weigh(int id, WeighWebOrderRequest request, CancellationToken cancellationToken) =>
        webOrders.WeighAsync(id, request, cancellationToken);

    [RequirePermission(Permissions.SalesCheese)]
    [HttpPost("{id:int}/offer")]
    public Task<WebOrderDetail> Offer(int id, OfferWebOrderRequest request, CancellationToken cancellationToken) =>
        webOrders.OfferAsync(id, request, cancellationToken);

    [RequirePermission(Permissions.SalesCheese)]
    [HttpPost("{id:int}/choice")]
    public Task<WebOrderDetail> Choose(int id, ChooseWebOrderRequest request, CancellationToken cancellationToken) =>
        webOrders.ChooseAsync(id, request, cancellationToken);

    [RequirePermission(Permissions.SalesCheese)]
    [HttpPost("{id:int}/complete")]
    public Task<WebOrderDetail> Complete(int id, CompleteWebOrderRequest request, CancellationToken cancellationToken) =>
        webOrders.CompleteAsync(id, request, cancellationToken);

    [RequirePermission(Permissions.SalesCheese)]
    [HttpPost("{id:int}/reject")]
    public Task<WebOrderDetail> Reject(int id, RejectWebOrderRequest request, CancellationToken cancellationToken) =>
        webOrders.RejectAsync(id, request, cancellationToken);

    [RequirePermission(Permissions.SalesCheese)]
    [HttpPost("{id:int}/cancel")]
    public Task<WebOrderDetail> Cancel(int id, RejectWebOrderRequest request, CancellationToken cancellationToken) =>
        webOrders.CancelAsync(id, request, cancellationToken);
}
