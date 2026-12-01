using Microsoft.EntityFrameworkCore;
using TecNM.Api.Core;
using TecNM.Api.Core.Entities;
using TecNM.Api.Core.Errors;

namespace TecNM.Api.Modules.Cheese;

/// <summary>Leche de las tandas: ordeñas propias y leche de cabra comprada a otros productores.</summary>
public sealed partial class CheeseService
{
    /// <summary>Una tanda usa leche del día en que se elabora o de hasta estos días antes.</summary>
    public const int MilkMaxAgeDays = 2;
    private const decimal MaxMilkLiters = 20_000m;
    private const decimal MaxPricePerLiter = 1_000m;

    public const string MilkFromOwn = "own";
    public const string MilkFromPurchase = "purchase";

    private sealed record MilkSource(int? MilkLotId, int? MilkPurchaseId, DateOnly Date, string Label, decimal Liters);

    // ------------------------------------------------------------------ Leche disponible

    /// <summary>
    /// Ordeñas y compras de leche con litros sin usar. Con <paramref name="madeOn"/> solo las que sirven para una tanda
    /// de ese día; con <paramref name="batchId"/> cuenta como disponible lo que ya usa esa tanda (para editarla).
    /// </summary>
    public async Task<IReadOnlyList<AvailableMilk>> ListAvailableMilkAsync(DateOnly? madeOn, int? batchId, CancellationToken cancellationToken)
    {
        var to = madeOn ?? RanchClock.Today;
        var from = madeOn is null ? to.AddDays(-MilkLotWindowDays) : to.AddDays(-MilkMaxAgeDays);

        var lots = await db.MilkLots.AsNoTracking()
            .Where(lot => lot.CollectionDate >= from && lot.CollectionDate <= to)
            .Select(lot => new { lot.Id, lot.Code, lot.CollectionDate, lot.TotalLiters, Goats = lot.Records.Count() })
            .ToListAsync(cancellationToken);
        var purchases = await db.MilkPurchases.AsNoTracking()
            .Where(purchase => purchase.PurchaseDate >= from && purchase.PurchaseDate <= to)
            .Select(purchase => new { purchase.Id, purchase.Code, purchase.PurchaseDate, purchase.Liters, Supplier = purchase.Supplier.CompanyName })
            .ToListAsync(cancellationToken);
        var (lotUse, purchaseUse) = await UsedMilkAsync(lots.Select(lot => lot.Id).ToList(), purchases.Select(purchase => purchase.Id).ToList(), batchId, cancellationToken);

        return lots
            .Select(lot => new AvailableMilk(MilkFromOwn, lot.Id, lot.Code, lot.CollectionDate, lot.TotalLiters,
                lotUse.GetValueOrDefault(lot.Id), lot.TotalLiters - lotUse.GetValueOrDefault(lot.Id), lot.Goats, null))
            .Concat(purchases.Select(purchase => new AvailableMilk(MilkFromPurchase, purchase.Id, purchase.Code, purchase.PurchaseDate, purchase.Liters,
                purchaseUse.GetValueOrDefault(purchase.Id), purchase.Liters - purchaseUse.GetValueOrDefault(purchase.Id), 0, purchase.Supplier)))
            .Where(item => item.AvailableLiters > 0)
            .OrderByDescending(item => item.Date).ThenBy(item => item.Source).ThenBy(item => item.Code)
            .ToList();
    }

    // ------------------------------------------------------------------ Compras de leche

    public async Task<IReadOnlyList<MilkPurchaseItem>> ListMilkPurchasesAsync(DateOnly? from, DateOnly? to, CancellationToken cancellationToken)
    {
        var (start, end) = Range(from, to);
        var purchases = await db.MilkPurchases.AsNoTracking().Include(purchase => purchase.Supplier)
            .Where(purchase => purchase.PurchaseDate >= start && purchase.PurchaseDate <= end)
            .OrderByDescending(purchase => purchase.PurchaseDate).ThenByDescending(purchase => purchase.Id)
            .ToListAsync(cancellationToken);
        return await ToMilkPurchaseItemsAsync(purchases, cancellationToken);
    }

    public async Task<MilkPurchaseItem> GetMilkPurchaseAsync(int id, CancellationToken cancellationToken)
    {
        var purchase = await db.MilkPurchases.AsNoTracking().Include(item => item.Supplier)
            .FirstOrDefaultAsync(item => item.Id == id, cancellationToken)
            ?? throw ApiException.NotFound("La compra de leche no existe.");
        return (await ToMilkPurchaseItemsAsync([purchase], cancellationToken))[0];
    }

    public async Task<MilkPurchaseItem> CreateMilkPurchaseAsync(SaveMilkPurchaseRequest request, CancellationToken cancellationToken)
    {
        var (supplierId, date, liters, price, notes) = await ValidateMilkPurchaseAsync(request, cancellationToken);
        var purchase = new MilkPurchase
        {
            Code = await NextMilkPurchaseCodeAsync(date, cancellationToken),
            SupplierId = supplierId,
            PurchaseDate = date,
            Liters = liters,
            PricePerLiter = price,
            Notes = notes,
        };
        db.MilkPurchases.Add(purchase);
        await db.SaveChangesAsync(cancellationToken);
        return await GetMilkPurchaseAsync(purchase.Id, cancellationToken);
    }

    public async Task<MilkPurchaseItem> UpdateMilkPurchaseAsync(int id, SaveMilkPurchaseRequest request, CancellationToken cancellationToken)
    {
        var purchase = await db.MilkPurchases.FirstOrDefaultAsync(item => item.Id == id, cancellationToken)
            ?? throw ApiException.NotFound("La compra de leche no existe.");
        var (supplierId, date, liters, price, notes) = await ValidateMilkPurchaseAsync(request, cancellationToken);
        var (_, used) = await UsedMilkAsync([], [id], null, cancellationToken);
        var usedLiters = used.GetValueOrDefault(id);
        if (usedLiters > 0 && date != purchase.PurchaseDate)
        {
            throw ApiException.Unprocessable($"La leche de {purchase.Code} ya se usó en una tanda; su fecha no se cambia.");
        }

        if (liters < usedLiters)
        {
            throw ApiException.Unprocessable($"De {purchase.Code} ya se usaron {usedLiters:0.##} L en tandas; no puede quedar en menos.");
        }

        purchase.SupplierId = supplierId;
        purchase.PurchaseDate = date;
        purchase.Liters = liters;
        purchase.PricePerLiter = price;
        purchase.Notes = notes;
        await db.SaveChangesAsync(cancellationToken);
        return await GetMilkPurchaseAsync(purchase.Id, cancellationToken);
    }

    public async Task DeleteMilkPurchaseAsync(int id, CancellationToken cancellationToken)
    {
        var purchase = await db.MilkPurchases.FirstOrDefaultAsync(item => item.Id == id, cancellationToken)
            ?? throw ApiException.NotFound("La compra de leche no existe.");
        var batches = await db.CheeseBatchMilk.AsNoTracking()
            .Where(milk => milk.MilkPurchaseId == id && milk.CheeseBatch.DeletedAt == null)
            .Select(milk => milk.CheeseBatch.Code)
            .ToListAsync(cancellationToken);
        if (batches.Count > 0)
        {
            throw ApiException.Conflict($"La leche de {purchase.Code} se usó en la tanda {string.Join(", ", batches)}; elimina la tanda primero.");
        }

        purchase.DeletedAt = DateTime.UtcNow;
        purchase.Status = 0;
        await db.SaveChangesAsync(cancellationToken);
    }

    private async Task<(int SupplierId, DateOnly Date, decimal Liters, decimal Price, string? Notes)> ValidateMilkPurchaseAsync(
        SaveMilkPurchaseRequest request, CancellationToken cancellationToken)
    {
        var supplierId = request.SupplierId ?? throw ApiException.BadRequest("Elige el productor que vendió la leche.");
        if (!await db.Suppliers.AnyAsync(supplier => supplier.Id == supplierId, cancellationToken))
        {
            throw ApiException.NotFound("El proveedor no existe.");
        }

        var date = request.PurchaseDate ?? throw ApiException.BadRequest("Indica la fecha de compra.");
        if (date > RanchClock.Today)
        {
            throw ApiException.Unprocessable("La fecha de compra no puede ser futura.");
        }

        var liters = request.Liters ?? throw ApiException.BadRequest("Indica los litros comprados.");
        if (liters <= 0 || liters > MaxMilkLiters || !TextInput.HasTwoDecimalsAtMost(liters))
        {
            throw ApiException.Unprocessable($"Los litros van de más de 0 a {MaxMilkLiters:#,0}, con dos decimales como máximo.");
        }

        var price = request.PricePerLiter ?? throw ApiException.BadRequest("Indica el precio por litro.");
        if (price < 0 || price > MaxPricePerLiter || !TextInput.HasTwoDecimalsAtMost(price))
        {
            throw ApiException.Unprocessable("El precio por litro va de $0 a $1,000 con dos decimales como máximo.");
        }

        return (supplierId, date, liters, price, CleanNotes(request.Notes));
    }

    private async Task<List<MilkPurchaseItem>> ToMilkPurchaseItemsAsync(IReadOnlyList<MilkPurchase> purchases, CancellationToken cancellationToken)
    {
        var (_, used) = await UsedMilkAsync([], purchases.Select(purchase => purchase.Id).ToList(), null, cancellationToken);
        return purchases.Select(purchase => new MilkPurchaseItem(
                purchase.Id,
                purchase.Code,
                purchase.SupplierId,
                purchase.Supplier.CompanyName,
                purchase.PurchaseDate,
                purchase.Liters,
                used.GetValueOrDefault(purchase.Id),
                purchase.PricePerLiter,
                decimal.Round(purchase.Liters * purchase.PricePerLiter, 2),
                purchase.Notes))
            .ToList();
    }

    private async Task<string> NextMilkPurchaseCodeAsync(DateOnly date, CancellationToken cancellationToken)
    {
        var code = $"CL-{date:yyyyMMdd}";
        var taken = await db.MilkPurchases.IgnoreQueryFilters()
            .Where(item => item.Code == code || item.Code.StartsWith(code + "-"))
            .Select(item => item.Code)
            .ToListAsync(cancellationToken);
        if (!taken.Contains(code))
        {
            return code;
        }

        var suffix = 2;
        while (taken.Contains($"{code}-{suffix}"))
        {
            suffix++;
        }

        return $"{code}-{suffix}";
    }

    // ------------------------------------------------------------------ Leche de una tanda

    /// <summary>Valida las leches pedidas para una tanda; sin litros usa lo que queda de cada una.</summary>
    private async Task<List<MilkSource>> ResolveMilkAsync(
        IReadOnlyList<BatchMilkRequest>? requests, int? legacyLotId, decimal? legacyLiters, DateOnly? madeOn, int? batchId, CancellationToken cancellationToken)
    {
        var items = (requests ?? []).Where(item => item.MilkLotId is not null || item.MilkPurchaseId is not null || item.Liters is not null).ToList();
        if (items.Count == 0)
        {
            if (legacyLotId is null)
            {
                throw ApiException.BadRequest("Elige la leche de la tanda: una ordeña o una compra de leche.");
            }

            items = [new BatchMilkRequest(legacyLotId, null, legacyLiters)];
        }

        if (items.Any(item => (item.MilkLotId is null) == (item.MilkPurchaseId is null)))
        {
            throw ApiException.BadRequest("Cada leche de la tanda es una ordeña o una compra de leche.");
        }

        var lotIds = items.Where(item => item.MilkLotId is not null).Select(item => item.MilkLotId!.Value).ToList();
        var purchaseIds = items.Where(item => item.MilkPurchaseId is not null).Select(item => item.MilkPurchaseId!.Value).ToList();
        if (lotIds.Distinct().Count() != lotIds.Count || purchaseIds.Distinct().Count() != purchaseIds.Count)
        {
            throw ApiException.BadRequest("Una leche aparece dos veces en la tanda.");
        }

        var lots = await db.MilkLots.AsNoTracking().Where(lot => lotIds.Contains(lot.Id))
            .ToDictionaryAsync(lot => lot.Id, cancellationToken);
        var purchases = await db.MilkPurchases.AsNoTracking().Where(purchase => purchaseIds.Contains(purchase.Id))
            .ToDictionaryAsync(purchase => purchase.Id, cancellationToken);
        var (lotUse, purchaseUse) = await UsedMilkAsync(lotIds, purchaseIds, batchId, cancellationToken);
        var batchCodes = await UsingBatchCodesAsync(lotIds, purchaseIds, batchId, cancellationToken);

        var result = new List<MilkSource>();
        foreach (var item in items)
        {
            DateOnly date;
            string label;
            decimal total;
            decimal used;
            string key;
            if (item.MilkLotId is int lotId)
            {
                var lot = lots.GetValueOrDefault(lotId) ?? throw ApiException.NotFound("La ordeña no existe.");
                (date, label, total, used, key) = (lot.CollectionDate, $"La ordeña del {Day(lot.CollectionDate)}", lot.TotalLiters, lotUse.GetValueOrDefault(lotId), $"L{lotId}");
            }
            else
            {
                var purchase = purchases.GetValueOrDefault(item.MilkPurchaseId!.Value) ?? throw ApiException.NotFound("La compra de leche no existe.");
                (date, label, total, used, key) = (purchase.PurchaseDate, $"La compra de leche {purchase.Code}", purchase.Liters, purchaseUse.GetValueOrDefault(purchase.Id), $"P{purchase.Id}");
            }

            var remaining = total - used;
            if (remaining <= 0)
            {
                throw ApiException.Conflict($"{label} ya se usó completa en la tanda {batchCodes.GetValueOrDefault(key, "anterior")}.");
            }

            var liters = item.Liters ?? remaining;
            if (liters <= 0 || !TextInput.HasTwoDecimalsAtMost(liters))
            {
                throw ApiException.Unprocessable("Los litros de cada leche deben ser mayores que 0, con dos decimales como máximo.");
            }

            if (liters > remaining)
            {
                throw ApiException.Unprocessable(used > 0
                    ? $"{label} juntó {total:0.##} L y quedan {remaining:0.##} L; la tanda no puede usar más."
                    : $"{label} juntó {total:0.##} L; la tanda no puede usar más.");
            }

            result.Add(new MilkSource(item.MilkLotId, item.MilkPurchaseId, date, label, liters));
        }

        return result;
    }

    private static void ValidateMilkDates(IReadOnlyList<MilkSource> milk, DateOnly madeOn)
    {
        foreach (var source in milk)
        {
            if (madeOn < source.Date)
            {
                throw ApiException.Unprocessable(source.MilkLotId is not null
                    ? $"La tanda no puede elaborarse antes de la ordeña del {Day(source.Date)}."
                    : $"La tanda no puede elaborarse antes de la compra de leche del {Day(source.Date)}.");
            }

            if (madeOn > source.Date.AddDays(MilkMaxAgeDays))
            {
                throw ApiException.Unprocessable($"La tanda del {Day(madeOn)} solo usa leche de ese día o de hasta {MilkMaxAgeDays} días antes; {char.ToLower(source.Label[0])}{source.Label[1..]} no lo es.");
            }
        }
    }

    /// <summary>Cambia la leche de una tanda: quita las que ya no van, ajusta litros y agrega las nuevas.</summary>
    private static void ReplaceMilk(CheeseBatch batch, IReadOnlyList<MilkSource> milk, DateTime now)
    {
        foreach (var current in batch.Milk.Where(row => row.DeletedAt is null).ToList())
        {
            var match = milk.FirstOrDefault(source => source.MilkLotId == current.MilkLotId && source.MilkPurchaseId == current.MilkPurchaseId);
            if (match is null)
            {
                current.DeletedAt = now;
                current.Status = 0;
            }
            else if (current.Liters != match.Liters)
            {
                current.Liters = match.Liters;
            }
        }

        batch.Milk.AddRange(milk
            .Where(source => !batch.Milk.Any(row => row.DeletedAt is null && row.MilkLotId == source.MilkLotId && row.MilkPurchaseId == source.MilkPurchaseId))
            .Select(source => new CheeseBatchMilk { MilkLotId = source.MilkLotId, MilkPurchaseId = source.MilkPurchaseId, Liters = source.Liters }));
        batch.LitersUsed = milk.Sum(source => source.Liters);
    }

    /// <summary>Litros ya usados por las tandas vigentes, sin contar la tanda indicada.</summary>
    private async Task<(Dictionary<int, decimal> Lots, Dictionary<int, decimal> Purchases)> UsedMilkAsync(
        IReadOnlyCollection<int> lotIds, IReadOnlyCollection<int> purchaseIds, int? batchId, CancellationToken cancellationToken)
    {
        var rows = await db.CheeseBatchMilk.AsNoTracking()
            .Where(milk => milk.CheeseBatch.DeletedAt == null && milk.CheeseBatchId != batchId
                && ((milk.MilkLotId != null && lotIds.Contains(milk.MilkLotId.Value))
                    || (milk.MilkPurchaseId != null && purchaseIds.Contains(milk.MilkPurchaseId.Value))))
            .Select(milk => new { milk.MilkLotId, milk.MilkPurchaseId, milk.Liters })
            .ToListAsync(cancellationToken);
        return (
            rows.Where(row => row.MilkLotId is not null).GroupBy(row => row.MilkLotId!.Value).ToDictionary(group => group.Key, group => group.Sum(row => row.Liters)),
            rows.Where(row => row.MilkPurchaseId is not null).GroupBy(row => row.MilkPurchaseId!.Value).ToDictionary(group => group.Key, group => group.Sum(row => row.Liters)));
    }

    private async Task<Dictionary<string, string>> UsingBatchCodesAsync(
        IReadOnlyCollection<int> lotIds, IReadOnlyCollection<int> purchaseIds, int? batchId, CancellationToken cancellationToken)
    {
        var rows = await db.CheeseBatchMilk.AsNoTracking()
            .Where(milk => milk.CheeseBatch.DeletedAt == null && milk.CheeseBatchId != batchId
                && ((milk.MilkLotId != null && lotIds.Contains(milk.MilkLotId.Value))
                    || (milk.MilkPurchaseId != null && purchaseIds.Contains(milk.MilkPurchaseId.Value))))
            .Select(milk => new { milk.MilkLotId, milk.MilkPurchaseId, milk.CheeseBatch.Code })
            .ToListAsync(cancellationToken);
        return rows
            .GroupBy(row => row.MilkLotId is not null ? $"L{row.MilkLotId}" : $"P{row.MilkPurchaseId}")
            .ToDictionary(group => group.Key, group => string.Join(", ", group.Select(row => row.Code).Distinct()));
    }

    private static BatchMilkItem ToBatchMilkItem(CheeseBatchMilk milk, IReadOnlyDictionary<int, int> goats) =>
        milk.MilkLot is { } lot
            ? new BatchMilkItem(MilkFromOwn, lot.Id, lot.Code, lot.CollectionDate, milk.Liters, goats.GetValueOrDefault(lot.Id), null)
            : new BatchMilkItem(MilkFromPurchase, milk.MilkPurchase!.Id, milk.MilkPurchase.Code, milk.MilkPurchase.PurchaseDate, milk.Liters, 0, milk.MilkPurchase.Supplier.CompanyName);
}
