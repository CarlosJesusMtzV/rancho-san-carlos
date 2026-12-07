using System.Globalization;
using Microsoft.EntityFrameworkCore;
using TecNM.Api.Core;
using TecNM.Api.Core.Entities;
using TecNM.Api.Core.Errors;
using TecNM.Api.Core.Security;
using TecNM.Api.Data;
using TecNM.Api.Modules.Sales;

namespace TecNM.Api.Modules.Dashboard;

/// <summary>Tablero del dueño y gráficas por periodo. Solo lee; cada sección respeta el permiso de su módulo.</summary>
public sealed class DashboardService([FromKeyedServices(TecNMDbContext.ReadOnlyKey)] TecNMDbContext db, ICurrentUser user, SalesService sales)
{
    private const short Cattle = 1;
    private const short Goats = 2;
    private const int StoreCustomerType = 1;
    private static readonly CultureInfo Mx = CultureInfo.GetCultureInfo("es-MX");

    // ------------------------------------------------------------------ Resumen

    public async Task<DashboardSummary> GetSummaryAsync(CancellationToken cancellationToken)
    {
        var today = RanchClock.Today;
        return new DashboardSummary(
            today,
            user.Has(Permissions.HerdRead) ? await HerdAsync(today, cancellationToken) : null,
            user.Has(Permissions.CheeseRead) ? await CheeseAsync(cancellationToken) : null,
            user.Has(Permissions.SalesCheese) || user.Has(Permissions.SalesLivestock) ? await SalesAsync(today, cancellationToken) : null,
            user.Has(Permissions.HealthRead) ? await HealthAsync(cancellationToken) : null,
            user.Has(Permissions.MilkingRead) || user.Has(Permissions.CheeseRead) ? await MilkingAsync(today, cancellationToken) : null);
    }

    private async Task<HerdSection> HerdAsync(DateOnly today, CancellationToken cancellationToken)
    {
        var animals = await db.Animals.AsNoTracking().Where(animal => animal.LifecycleStatus == AnimalLifecycle.Active)
            .Select(animal => new { animal.SpeciesId, animal.Sex, animal.IsSire, animal.BirthDate })
            .ToListAsync(cancellationToken);
        bool YoungerThan(DateOnly? born, int months) => born is { } date && date > today.AddMonths(-months);

        var cattle = animals.Where(animal => animal.SpeciesId == Cattle).ToList();
        var goats = animals.Where(animal => animal.SpeciesId == Goats).ToList();
        var cattleGroups = new List<HerdGroup>
        {
            new("Vacas", cattle.Count(a => a.Sex == "F" && !YoungerThan(a.BirthDate, 18))),
            new("Becerras", cattle.Count(a => a.Sex == "F" && YoungerThan(a.BirthDate, 18))),
            new("Becerros", cattle.Count(a => a.Sex == "M" && !a.IsSire && YoungerThan(a.BirthDate, 18))),
            new("Toros y sementales", cattle.Count(a => a.Sex == "M" && (a.IsSire || !YoungerThan(a.BirthDate, 18)))),
        };
        var goatGroups = new List<HerdGroup>
        {
            new("Chivas", goats.Count(a => a.Sex == "F" && !YoungerThan(a.BirthDate, 6))),
            new("Cabritas", goats.Count(a => a.Sex == "F" && YoungerThan(a.BirthDate, 6))),
            new("Cabritos", goats.Count(a => a.Sex == "M" && !a.IsSire && YoungerThan(a.BirthDate, 6))),
            new("Sementales y machos", goats.Count(a => a.Sex == "M" && (a.IsSire || !YoungerThan(a.BirthDate, 6)))),
        };

        var calves = await db.CalfSaleCandidates.AsNoTracking().Select(calf => calf.ReachedSaleTarget).ToListAsync(cancellationToken);
        var kids = await db.KidSaleCandidates.AsNoTracking().Select(kid => kid.ReachedSaleTarget).ToListAsync(cancellationToken);
        return new HerdSection(cattle.Count, cattleGroups, goats.Count, goatGroups, calves.Count, calves.Count(ready => ready), kids.Count, kids.Count(ready => ready));
    }

    private async Task<CheeseSection> CheeseAsync(CancellationToken cancellationToken)
    {
        var stock = await db.CheeseStock.AsNoTracking().Where(item => item.Available > 0).ToListAsync(cancellationToken);
        var products = await db.Products.AsNoTracking().Where(product => product.Sku.StartsWith("QSO-")).OrderBy(product => product.Id)
            .Select(product => new { product.Sku, product.Name, product.SaleUnit }).ToListAsync(cancellationToken);
        var lines = products.Select(product =>
        {
            var entries = stock.Where(item => item.Sku == product.Sku).ToList();
            long? pieces = product.SaleUnit == Product.UnitKg && entries.Any(item => item.PiecesIn is not null)
                ? entries.Sum(item => (long)(Cheese.CheeseService.PiecesLeft(item) ?? 0))
                : null;
            return new CheeseStockLine(product.Sku, product.Name, product.SaleUnit, entries.Sum(item => item.Available), pieces);
        }).ToList();
        var lastBatch = await db.CheeseBatches.AsNoTracking().OrderByDescending(batch => batch.MadeOn).Select(batch => (DateOnly?)batch.MadeOn).FirstOrDefaultAsync(cancellationToken);
        return new CheeseSection(lines, lastBatch);
    }

    private async Task<SalesSection> SalesAsync(DateOnly today, CancellationToken cancellationToken)
    {
        var summary = await sales.GetSummaryAsync(cancellationToken);
        var web = await db.WebOrders.AsNoTracking()
            .Where(order => order.WebStatus == WebOrder.Pending || order.WebStatus == WebOrder.Confirmed)
            .Select(order => order.WebStatus).ToListAsync(cancellationToken);
        return new SalesSection(summary.PendingOrders, summary.DueSoon, web.Count(status => status == WebOrder.Pending), web.Count(status => status == WebOrder.Confirmed),
            user.Has(Permissions.PaymentsView) ? summary.MonthTotal : null);
    }

    private async Task<HealthSection> HealthAsync(CancellationToken cancellationToken)
    {
        // Las vacas no se ordeñan: su retiro de leche no cuenta.
        var rows = (await db.ActiveWithdrawals.AsNoTracking().ToListAsync(cancellationToken))
            .Select(row => { if (row.SpeciesId == Cattle) row.MilkAllowedFrom = null; return row; })
            .Where(row => row.MilkAllowedFrom is not null || row.MeatAllowedFrom is not null)
            .ToList();
        var animals = rows
            .OrderBy(row => new[] { row.MilkAllowedFrom, row.MeatAllowedFrom }.Max())
            .Select(row => new WithdrawalLine(row.AnimalId, row.VisualTag, row.SpeciesId == Cattle ? "Vaca" : "Chiva", row.MilkAllowedFrom, row.MeatAllowedFrom))
            .Take(12)
            .ToList();
        return new HealthSection(rows.Count(row => row.MilkAllowedFrom is not null), rows.Count(row => row.MeatAllowedFrom is not null), animals);
    }

    private async Task<MilkingSection> MilkingAsync(DateOnly today, CancellationToken cancellationToken)
    {
        var lots = await db.MilkLots.AsNoTracking().Where(lot => lot.CollectionDate > today.AddDays(-7) && lot.CollectionDate <= today)
            .Select(lot => new { lot.CollectionDate, lot.TotalLiters, Goats = lot.Records.Count })
            .OrderByDescending(lot => lot.CollectionDate).ToListAsync(cancellationToken);
        var last = lots.FirstOrDefault();
        var purchased = last is null ? 0 : await db.MilkPurchases.AsNoTracking().Where(purchase => purchase.PurchaseDate == last.CollectionDate)
            .SumAsync(purchase => purchase.Liters, cancellationToken);
        var average = lots.Count == 0 ? 0 : decimal.Round(lots.Sum(lot => lot.TotalLiters) / 7, 1);
        return new MilkingSection(last?.CollectionDate, last?.TotalLiters ?? 0, last?.Goats ?? 0, purchased, average);
    }

    // ------------------------------------------------------------------ Gráficas

    private sealed record Buckets(string Group, List<DateOnly> Starts, DateOnly From, DateOnly To)
    {
        public int IndexOf(DateOnly date)
        {
            if (date < From || date > To)
            {
                return -1;
            }

            for (var i = Starts.Count - 1; i >= 0; i--)
            {
                if (date >= Starts[i])
                {
                    return i;
                }
            }

            return -1;
        }
    }

    private static readonly Dictionary<string, int> MaxPeriods = new() { ["day"] = 400, ["week"] = 260, ["month"] = 120, ["year"] = 50 };

    private static DateOnly Align(string group, DateOnly date) => group switch
    {
        "day" => date,
        "week" => date.AddDays(-(((int)date.DayOfWeek + 6) % 7)),
        "month" => new DateOnly(date.Year, date.Month, 1),
        _ => new DateOnly(date.Year, 1, 1),
    };

    private static DateOnly Next(string group, DateOnly start) => group switch
    {
        "day" => start.AddDays(1),
        "week" => start.AddDays(7),
        "month" => start.AddMonths(1),
        _ => start.AddYears(1),
    };

    /// <summary>
    /// Periodos de «from» a «to» (sin pasar de hoy). Sin rango: los últimos 30 días, 12 semanas (de lunes a domingo),
    /// 12 meses o 5 años. Las semanas empiezan en lunes.
    /// </summary>
    private static Buckets MakeBuckets(string? group, DateOnly? from, DateOnly? to, DateOnly today)
    {
        group ??= "week";
        if (!MaxPeriods.TryGetValue(group, out var max))
        {
            throw ApiException.BadRequest("Agrupa por día, semana, mes o año.");
        }

        var end = to is { } until && until < today ? until : today;
        var start = from ?? group switch
        {
            "day" => end.AddDays(-29),
            "week" => Align(group, end).AddDays(-77),
            "month" => Align(group, end).AddMonths(-11),
            _ => Align(group, end).AddYears(-4),
        };
        if (start > end)
        {
            throw ApiException.BadRequest("La fecha «desde» debe ir antes de «hasta».");
        }

        var starts = new List<DateOnly>();
        for (var period = Align(group, start); period <= end; period = Next(group, period))
        {
            if (starts.Count == max)
            {
                throw ApiException.BadRequest(group == "day"
                    ? $"Por día se ven hasta {max} días; agrupa por semana o por mes."
                    : $"El rango es muy largo para agrupar así (hasta {max} periodos).");
            }

            starts.Add(period);
        }

        return new Buckets(group, starts, start, end);
    }

    private static string Label(string group, DateOnly start) => group switch
    {
        "day" => start.ToString("dd/MM", Mx),
        "week" => start.ToString("dd/MM", Mx),
        "year" => start.Year.ToString(Mx),
        _ => Mx.TextInfo.ToTitleCase(start.ToString("MMM yy", Mx).Replace(".", "")),
    };

    private static ChartSeries Series<T>(Buckets buckets, string key, string label, IEnumerable<T> rows, Func<T, DateOnly> date, Func<T, decimal> value)
    {
        var values = new decimal[buckets.Starts.Count];
        foreach (var row in rows)
        {
            var index = buckets.IndexOf(date(row));
            if (index >= 0)
            {
                values[index] += value(row);
            }
        }

        return new ChartSeries(key, label, values.Select(item => decimal.Round(item, 2)).ToList());
    }

    public async Task<DashboardCharts> GetChartsAsync(string? group, string? only, DateOnly? rangeFrom, DateOnly? rangeTo, CancellationToken cancellationToken)
    {
        var buckets = MakeBuckets(group, rangeFrom, rangeTo, RanchClock.Today);
        var from = buckets.From;
        var today = buckets.To;
        // only: lista separada por comas para pedir solo esas gráficas; «cheese» trae las tres de quesería.
        var wanted = (only ?? "").Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries).ToHashSet(StringComparer.OrdinalIgnoreCase);
        bool Want(string key) => wanted.Count == 0 || wanted.Contains(key);
        bool WantCheese(string key) => Want(key) || wanted.Contains("cheese");

        List<ChartSeries>? births = null;
        if (Want("births") && user.Has(Permissions.ReproRead))
        {
            var rows = await db.BirthEvents.AsNoTracking().Where(birth => birth.BirthDate >= from && birth.BirthDate <= today)
                .Select(birth => new { birth.BirthDate, birth.Dam.SpeciesId, birth.OffspringCount }).ToListAsync(cancellationToken);
            births =
            [
                Series(buckets, "goats", "Cabritos nacidos", rows.Where(row => row.SpeciesId == Goats), row => row.BirthDate, row => row.OffspringCount),
                Series(buckets, "cattle", "Becerros nacidos", rows.Where(row => row.SpeciesId == Cattle), row => row.BirthDate, row => row.OffspringCount),
            ];
        }

        List<ChartSeries>? milking = null;
        if (Want("milking") && user.Has(Permissions.MilkingRead))
        {
            var lots = await db.MilkLots.AsNoTracking().Where(lot => lot.CollectionDate >= from && lot.CollectionDate <= today)
                .Select(lot => new { lot.CollectionDate, lot.TotalLiters }).ToListAsync(cancellationToken);
            milking = [Series(buckets, "own", "Litros de ordeña propia", lots, lot => lot.CollectionDate, lot => lot.TotalLiters)];
        }

        List<ChartSeries>? purchases = null, batches = null, batchPieces = null, cheeseSold = null, asadero = null;
        List<StoreConsumption>? stores = null;
        if (user.Has(Permissions.CheeseRead) && WantCheese("milkPurchases"))
        {
            var milk = await db.MilkPurchases.AsNoTracking().Where(purchase => purchase.PurchaseDate >= from && purchase.PurchaseDate <= today)
                .Select(purchase => new { purchase.PurchaseDate, purchase.Liters, purchase.SupplierId, purchase.Supplier.CompanyName }).ToListAsync(cancellationToken);
            purchases = milk.GroupBy(row => new { row.SupplierId, row.CompanyName })
                .OrderByDescending(supplier => supplier.Sum(row => row.Liters))
                .Select(supplier => Series(buckets, $"s{supplier.Key.SupplierId}", supplier.Key.CompanyName, supplier, row => row.PurchaseDate, row => row.Liters))
                .ToList();
        }

        if (user.Has(Permissions.CheeseRead) && WantCheese("batches"))
        {
            var outputs = await db.CheeseBatchOutputs.AsNoTracking().Where(output => output.CheeseBatch.MadeOn >= from && output.CheeseBatch.MadeOn <= today)
                .Select(output => new { output.CheeseBatch.MadeOn, output.Product.Sku, output.Quantity, output.Pieces, output.Product.SaleUnit, output.Product.PieceWeightKg })
                .ToListAsync(cancellationToken);
            batches =
            [
                Series(buckets, "QSO-CAN", "Canasta (kg)", outputs.Where(row => row.Sku == "QSO-CAN"), row => row.MadeOn, row => row.Quantity),
                Series(buckets, "QSO-PAN", "Panela (kg)", outputs.Where(row => row.Sku == "QSO-PAN"), row => row.MadeOn, row => row.Quantity * (row.PieceWeightKg ?? 1)),
            ];
            // Piezas: canasta (las que se anotaron) y panela (cada pieza es 1 kg).
            batchPieces =
            [
                Series(buckets, "QSO-CAN", "Canasta (piezas)", outputs.Where(row => row.Sku == "QSO-CAN"), row => row.MadeOn, row => row.Pieces ?? 0),
                Series(buckets, "QSO-PAN", "Panela (piezas)", outputs.Where(row => row.Sku == "QSO-PAN"), row => row.MadeOn, row => row.Quantity),
            ];
        }

        if (user.Has(Permissions.CheeseRead) && WantCheese("sold"))
        {
            if (user.Has(Permissions.SalesCheese))
            {
                var sold = await db.OrderItems.AsNoTracking()
                    .Where(item => item.Order.OrderStatus == Order.Delivered && item.Order.DeliveredOn >= from && item.Order.DeliveredOn <= today
                        && item.Product.Sku.StartsWith("QSO-"))
                    .Select(item => new
                    {
                        Day = item.Order.DeliveredOn!.Value,
                        item.OrderId,
                        item.Order.CustomerId,
                        item.Order.Customer.LegalName,
                        item.Order.Customer.CustomerTypeId,
                        item.Product.Sku,
                        item.Product.SaleUnit,
                        item.Product.PieceWeightKg,
                        item.Quantity,
                        item.Pieces,
                    })
                    .ToListAsync(cancellationToken);
                decimal Kg(decimal quantity, string unit, decimal? pieceKg) => unit == Product.UnitKg ? quantity : quantity * (pieceKg ?? 1);
                cheeseSold =
                [
                    Series(buckets, "QSO-CAN", "Canasta", sold.Where(row => row.Sku == "QSO-CAN"), row => row.Day, row => row.Quantity),
                    Series(buckets, "QSO-PAN", "Panela", sold.Where(row => row.Sku == "QSO-PAN"), row => row.Day, row => Kg(row.Quantity, row.SaleUnit, row.PieceWeightKg)),
                    Series(buckets, "QSO-ASA", "Asadero", sold.Where(row => row.Sku == "QSO-ASA"), row => row.Day, row => Kg(row.Quantity, row.SaleUnit, row.PieceWeightKg)),
                ];

                var bought = await db.CheesePurchases.AsNoTracking()
                    .Where(purchase => purchase.PurchaseDate >= from && purchase.PurchaseDate <= today && purchase.Product.Sku == "QSO-ASA")
                    .Select(purchase => new { purchase.PurchaseDate, purchase.Quantity }).ToListAsync(cancellationToken);
                asadero =
                [
                    Series(buckets, "bought", "Comprado (piezas)", bought, row => row.PurchaseDate, row => row.Quantity),
                    Series(buckets, "sold", "Vendido (piezas)", sold.Where(row => row.Sku == "QSO-ASA"), row => row.Day, row => row.Quantity),
                ];

                stores = sold.Where(row => row.CustomerTypeId == StoreCustomerType && row.Sku == "QSO-CAN")
                    .GroupBy(row => new { row.CustomerId, row.LegalName })
                    .Select(store =>
                    {
                        var weighed = store.Where(row => row.Pieces is > 0).ToList();
                        var pieces = weighed.Sum(row => (int)row.Pieces!.Value);
                        var series = Series(buckets, "kg", "kg", store, row => row.Day, row => row.Quantity);
                        return new StoreConsumption(store.Key.CustomerId, store.Key.LegalName, store.Select(row => row.OrderId).Distinct().Count(), pieces,
                            decimal.Round(store.Sum(row => row.Quantity), 2), pieces > 0 ? decimal.Round(weighed.Sum(row => row.Quantity) / pieces, 2) : null, series.Values);
                    })
                    .OrderByDescending(store => store.Kg)
                    .ToList();
            }
        }

        return new DashboardCharts(buckets.Group, buckets.Starts, buckets.Starts.Select(start => Label(buckets.Group, start)).ToList(),
            births, milking, purchases, batches, cheeseSold, asadero, stores, batchPieces, buckets.From, buckets.To,
            buckets.From > buckets.Starts[0], Next(buckets.Group, buckets.Starts[^1]).AddDays(-1) > buckets.To);
    }
}
