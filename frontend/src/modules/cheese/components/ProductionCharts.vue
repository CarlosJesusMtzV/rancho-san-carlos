<script setup lang="ts">
import { DashboardChart } from '../../home'
</script>

<template>
  <!-- Producción de las tandas: cada gráfica en su tarjeta, con su propio filtro de periodo y rango de fechas. -->
  <div class="stack">
    <DashboardChart
      title="Producción: kilos"
      description="Lo que salió de las tandas. El asadero no se produce: se compra en piezas de medio kilo."
      source="batches"
      :pick="(data) => data.batches"
      unit="kg"
      tone="cheese"
      storage-key="queseria-kilos"
    />
    <DashboardChart
      title="Producción: piezas"
      description="Canasta: las piezas anotadas en la tanda. Panela: cada pieza es 1 kg."
      source="batches"
      :pick="(data) => data.batchPieces"
      unit="piezas"
      unit-singular="pieza"
      :decimals="0"
      tone="cheese"
      storage-key="queseria-piezas"
    />
  </div>
</template>
