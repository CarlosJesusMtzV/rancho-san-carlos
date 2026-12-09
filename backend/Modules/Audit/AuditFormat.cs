using System.Globalization;
using System.Text.RegularExpressions;

namespace TecNM.Api.Modules.Audit;

/// <summary>
/// Cómo se muestra la bitácora a una persona: nombre de cada campo en español, valores con su unidad
/// (kg, L, $, días), fechas legibles y los códigos de la base (sold, pickup…) traducidos.
/// </summary>
public static partial class AuditFormat
{
    private static readonly CultureInfo Mexico = CultureInfo.GetCultureInfo("es-MX");
    private static readonly TimeSpan RanchOffset = TimeSpan.FromHours(-6);

    /// <summary>Campos que no se muestran: el id va en el encabezado y la baja ya la dice la acción.</summary>
    public static readonly HashSet<string> Hidden = ["id", "status", "created_at", "created_by", "updated_at", "updated_by", "deleted_at", "deleted_by", "password_hash"];

    /// <summary>Campos con el nombre del registro, en orden de preferencia, para el título de cada cambio.</summary>
    public static readonly string[] NameFields =
        ["visual_tag", "name", "full_name", "legal_name", "company_name", "commercial_name", "customer_name", "folio", "code", "username", "fiscal_folio", "course_name"];

    /// <summary>Si el registro no tiene nombre propio, se describe con sus referencias (las dos primeras que tenga).</summary>
    public static readonly string[] DescribingReferences =
        ["animal_id", "attendance_check_id", "product_id", "supply_id", "customer_id", "user_id", "role_id", "cheese_batch_id", "milk_lot_id", "slaughter_run_id",
         "veterinarian_id", "web_order_id", "order_id"];

    public static readonly IReadOnlyDictionary<string, string> Labels = new Dictionary<string, string>
    {
        ["account_last4"] = "Últimos 4 dígitos", ["active"] = "Activo", ["active_ingredient"] = "Ingrediente activo", ["address"] = "Dirección",
        ["adjustment_date"] = "Fecha del ajuste", ["alias"] = "Alias", ["amount"] = "Monto", ["animal_id"] = "Animal",
        ["attendance_check_id"] = "Pase de lista", ["check_date"] = "Fecha", ["feed"] = "Alimento", ["present"] = "Vino",
        ["available_quantity"] = "Disponible", ["bank_account_id"] = "Cuenta bancaria", ["bank_name"] = "Banco", ["base_salary"] = "Sueldo base",
        ["birth_date"] = "Fecha de nacimiento", ["birth_event_id"] = "Parto", ["birth_weight_kg"] = "Peso al nacer", ["breed_id"] = "Raza",
        ["carcass_weight_kg"] = "Peso en canal", ["category"] = "Categoría", ["check_in_at"] = "Entrada", ["check_out_at"] = "Salida",
        ["cheese_batch_id"] = "Tanda", ["cheese_batch_output_id"] = "Queso de la tanda", ["cheese_purchase_id"] = "Compra de queso",
        ["code"] = "Código", ["collection_date"] = "Fecha de ordeña", ["commercial_name"] = "Nombre comercial", ["company_name"] = "Empresa",
        ["complications"] = "Complicaciones", ["contact_name"] = "Contacto", ["cost"] = "Costo", ["cost_center_id"] = "Centro de costo",
        ["course_name"] = "Curso", ["current_balance"] = "Saldo", ["customer_id"] = "Cliente", ["customer_name"] = "Cliente",
        ["customer_notes"] = "Notas del cliente", ["customer_type_id"] = "Tipo de cliente", ["dam_id"] = "Madre", ["deductions"] = "Deducciones",
        ["default_meat_withdrawal_days"] = "Retiro de carne", ["default_milk_withdrawal_days"] = "Retiro de leche", ["delivered_on"] = "Entregado el",
        ["delivery_address"] = "Dirección de entrega", ["delivery_city"] = "Ciudad", ["delivery_type"] = "Entrega", ["department_id"] = "Departamento",
        ["description"] = "Descripción", ["diagnosis"] = "Diagnóstico", ["diet_id"] = "Dieta", ["division"] = "División", ["dose"] = "Dosis",
        ["email"] = "Correo", ["employee_id"] = "Empleado", ["estimated_delivery_date"] = "Entrega estimada", ["event_date"] = "Fecha",
        ["event_type"] = "Tipo de evento", ["exit_date"] = "Fecha de salida", ["expense_date"] = "Fecha del gasto", ["failed_logins"] = "Intentos fallidos",
        ["fed_at"] = "Hora de alimentación", ["first_name"] = "Nombre", ["fiscal_folio"] = "Folio fiscal", ["folio"] = "Folio", ["full_name"] = "Nombre",
        ["genetics_notes"] = "Notas genéticas", ["gross_amount"] = "Sueldo bruto", ["handoff"] = "Se entregó", ["health_event_id"] = "Evento de sanidad",
        ["hire_date"] = "Fecha de ingreso", ["is_sire"] = "Semental", ["issue_date"] = "Fecha de emisión", ["kid_slaughter_id"] = "Canal",
        ["kind"] = "Clase", ["last_login_at"] = "Último acceso", ["last_name"] = "Apellidos", ["legal_name"] = "Nombre o razón social",
        ["life_stage"] = "Etapa", ["lifecycle_status"] = "Situación", ["live_weight_kg"] = "Peso en pie", ["liters"] = "Litros",
        ["liters_used"] = "Litros usados", ["locked_until"] = "Bloqueado hasta", ["lot_id"] = "Situación de manejo", ["made_on"] = "Fecha de elaboración",
        ["markings"] = "Señas", ["meat_withdrawal_days"] = "Retiro de carne", ["medication_cost"] = "Costo de medicamento", ["milk_lot_id"] = "Ordeña",
        ["milk_purchase_id"] = "Compra de leche", ["milk_withdrawal_days"] = "Retiro de leche", ["movement_date"] = "Fecha", ["movement_type"] = "Movimiento",
        ["must_change_password"] = "Debe cambiar su contraseña", ["name"] = "Nombre", ["net_amount"] = "Sueldo neto", ["notes"] = "Notas",
        ["occurred_at"] = "Fecha", ["offer_choice"] = "Eligió", ["offer_date"] = "Fecha propuesta", ["official_tag"] = "Arete oficial",
        ["offspring_count"] = "Crías", ["order_date"] = "Fecha del pedido", ["order_id"] = "Venta", ["order_status"] = "Estado", ["origin"] = "Origen",
        ["original_kg"] = "Kilos pedidos", ["package_description"] = "Presentación", ["parent_id"] = "Pedido original", ["pay_date"] = "Fecha de pago",
        ["payment_date"] = "Fecha de pago", ["payment_method"] = "Forma de pago", ["phone"] = "Teléfono", ["piece_weight_kg"] = "Peso por pieza",
        ["pieces"] = "Piezas", ["position_id"] = "Puesto", ["price_per_liter"] = "Precio por litro", ["product_id"] = "Producto",
        ["product_type_id"] = "Tipo de producto", ["production_purpose"] = "Propósito", ["production_stage"] = "Etapa productiva",
        ["purchase_date"] = "Fecha de compra", ["purchase_order_id"] = "Orden de compra", ["purpose"] = "Propósito", ["quantity"] = "Cantidad",
        ["quantity_kg"] = "Kilos", ["reason"] = "Motivo", ["reference"] = "Referencia", ["requested_date"] = "Fecha solicitada",
        ["response_notes"] = "Respuesta al cliente", ["rfc"] = "RFC", ["role_id"] = "Rol", ["run_date"] = "Fecha de matanza", ["sale_unit"] = "Se vende por",
        ["scheduled_date"] = "Fecha de entrega", ["service_fee"] = "Honorarios", ["sex"] = "Sexo", ["shipping_cost"] = "Costo de envío", ["sire_id"] = "Padre",
        ["sku"] = "Clave", ["slaughter_run_id"] = "Jornada de matanza", ["slaughterhouse"] = "Rastro", ["species_id"] = "Especie",
        ["stillborn_count"] = "Nacidos muertos", ["subtotal"] = "Subtotal", ["supervisor_id"] = "Supervisor", ["supplier_id"] = "Proveedor",
        ["supply_id"] = "Medicamento o insumo", ["supply_type_id"] = "Tipo de insumo", ["taxes"] = "Impuestos", ["total"] = "Total", ["total_kg"] = "Kilos",
        ["total_liters"] = "Litros", ["training_date"] = "Fecha", ["transaction_id"] = "Movimiento", ["transaction_type"] = "Tipo", ["unit_cost"] = "Costo unitario",
        ["unit_price"] = "Precio unitario", ["user_id"] = "Usuario", ["username"] = "Usuario", ["vet_visit_id"] = "Visita", ["veterinarian_id"] = "Veterinario",
        ["visit_date"] = "Fecha de visita", ["visual_tag"] = "Arete", ["web_order_id"] = "Pedido de la página", ["web_status"] = "Estado", ["weighed"] = "Ya se pesó",
        ["weighed_on"] = "Fecha de pesaje", ["weight_kg"] = "Peso",
    };

    private static readonly Dictionary<string, Dictionary<string, string>> Codes = new()
    {
        ["sex"] = new() { ["M"] = "Macho", ["F"] = "Hembra" },
        ["origin"] = new() { ["born_on_ranch"] = "Nació en el rancho", ["purchased"] = "Comprado" },
        ["lifecycle_status"] = new() { ["active"] = "En el hato", ["sold"] = "Vendido", ["slaughtered"] = "Sacrificado", ["dead"] = "Muerto", ["culled"] = "Desechado" },
        ["purpose"] = new() { ["meat"] = "Carne", ["milk"] = "Leche", ["meat_milk"] = "Carne y leche" },
        ["production_purpose"] = new() { ["meat"] = "Carne", ["kids_and_milk"] = "Cabritos y leche" },
        ["category"] = new()
        {
            ["feed"] = "Alimento", ["medicine"] = "Medicamento", ["vaccine"] = "Vacuna", ["semen"] = "Semen", ["cheese_input"] = "Insumo de quesería",
            ["packaging"] = "Empaque", ["other"] = "Otro",
        },
        ["movement_type"] = new()
        {
            ["purchase"] = "Compra", ["take_out"] = "Salida para usarse", ["finished"] = "Se terminó", ["adjust_in"] = "Ajuste de entrada", ["adjust_out"] = "Ajuste de salida",
        },
        ["event_type"] = new()
        {
            ["vaccination"] = "Vacunación", ["deworming"] = "Desparasitación", ["vitamins"] = "Vitaminas", ["illness"] = "Enfermedad", ["injury"] = "Lesión",
            ["checkup"] = "Revisión", ["other"] = "Otro",
        },
        ["kind"] = new() { ["cheese"] = "Queso propio", ["resale"] = "Reventa", ["livestock"] = "Ganado en pie", ["carcass"] = "Canal" },
        ["sale_unit"] = new() { ["kg"] = "Kilo", ["piece"] = "Pieza", ["head"] = "Cabeza" },
        ["order_status"] = new()
        {
            ["quote"] = "Cotización", ["confirmed"] = "Confirmado", ["delivered"] = "Entregado", ["cancelled"] = "Cancelado", ["draft"] = "Borrador",
            ["sent"] = "Enviada", ["received"] = "Recibida",
        },
        ["delivery_type"] = new() { ["pickup"] = "Recoge en el rancho", ["delivery"] = "A domicilio" },
        ["web_status"] = new()
        {
            ["pending"] = "Por confirmar", ["offered"] = "Propuesta enviada", ["confirmed"] = "Confirmado", ["completed"] = "Entregado",
            ["rejected"] = "Rechazado", ["cancelled"] = "Cancelado",
        },
        ["offer_choice"] = new() { ["split"] = "Lo que hay hoy y el resto otro día", ["later"] = "Todo junto otro día", ["partial"] = "Solo lo que hay hoy" },
        ["handoff"] = new() { ["pickup"] = "Lo recogió", ["shipped"] = "Se le envió" },
        ["payment_method"] = new() { ["cash"] = "Efectivo", ["transfer"] = "Transferencia", ["card"] = "Tarjeta", ["check"] = "Cheque" },
        ["reason"] = new() { ["waste"] = "Merma", ["own_use"] = "Consumo propio", ["gift"] = "Regalo" },
        ["transaction_type"] = new() { ["income"] = "Ingreso", ["expense"] = "Gasto" },
        ["division"] = new() { ["general"] = "General", ["livestock"] = "Ganadería", ["cheese"] = "Quesería" },
    };

    private static readonly HashSet<string> Money =
    [
        "amount", "base_salary", "cost", "current_balance", "deductions", "gross_amount", "medication_cost", "net_amount", "price_per_liter",
        "service_fee", "shipping_cost", "subtotal", "taxes", "total", "unit_cost", "unit_price",
    ];

    private static readonly HashSet<string> Liters = ["liters", "liters_used", "total_liters"];

    /// <summary>Cantidades que se muestran como número; lo demás (teléfono, RFC, folio, clave…) va tal cual, aunque sean dígitos.</summary>
    private static readonly HashSet<string> Counts =
        ["quantity", "pieces", "available_quantity", "offspring_count", "stillborn_count", "failed_logins"];

    public static string Label(string field) => Labels.TryGetValue(field, out var label) ? label : Humanize(field);

    /// <summary>Orden en pantalla: primero el nombre, luego las referencias y al final lo demás, por etiqueta.</summary>
    public static int Rank(string field) => Array.IndexOf(NameFields, field) is >= 0 and var index ? index : field.EndsWith("_id") ? 100 : 200;

    /// <summary>El valor como lo lee una persona. <paramref name="reference"/> es el nombre ya resuelto si el campo apunta a otro registro.</summary>
    public static string? Value(string field, string? raw, string? reference)
    {
        if (raw is null || raw.Length == 0)
        {
            return null;
        }

        if (reference is not null)
        {
            return reference;
        }

        if (raw is "true" or "false")
        {
            return raw == "true" ? "Sí" : "No";
        }

        if (Codes.TryGetValue(field, out var codes) && codes.TryGetValue(raw, out var code))
        {
            return code;
        }

        if (DateOnly.TryParseExact(raw, "yyyy-MM-dd", CultureInfo.InvariantCulture, DateTimeStyles.None, out var day))
        {
            return Day(day);
        }

        if (raw.Length > 10 && raw[4] == '-' && raw[10] == 'T' && DateTimeOffset.TryParse(raw, CultureInfo.InvariantCulture, DateTimeStyles.AssumeUniversal, out var moment))
        {
            var local = moment.ToOffset(RanchOffset);
            return $"{Day(DateOnly.FromDateTime(local.DateTime))}, {local:HH:mm}";
        }

        if (IsNumeric(field) && decimal.TryParse(raw, NumberStyles.Number, CultureInfo.InvariantCulture, out var number))
        {
            if (Money.Contains(field))
            {
                return number.ToString("C2", Mexico);
            }

            var plain = number.ToString("#,0.###", Mexico);
            if (field.EndsWith("_kg"))
            {
                return $"{plain} kg";
            }

            if (Liters.Contains(field))
            {
                return $"{plain} L";
            }

            if (field.EndsWith("_withdrawal_days"))
            {
                return number == 1 ? "1 día" : $"{plain} días";
            }

            if (field.EndsWith("_id"))
            {
                return $"#{plain}";
            }

            return plain;
        }

        return raw;
    }

    private static bool IsNumeric(string field) =>
        Money.Contains(field) || Liters.Contains(field) || Counts.Contains(field) || field.EndsWith("_kg") || field.EndsWith("_days") || field.EndsWith("_id");

    public static string Day(DateOnly day) => day.ToString("d 'de' MMM yyyy", Mexico).Replace(".", "");

    private static string Humanize(string field)
    {
        var words = UnderscoreRegex().Replace(field.EndsWith("_id") ? field[..^3] : field, " ");
        return words.Length == 0 ? field : char.ToUpperInvariant(words[0]) + words[1..];
    }

    [GeneratedRegex("_+")]
    private static partial Regex UnderscoreRegex();
}
