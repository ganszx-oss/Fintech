import { ref } from 'vue';

export function useTableDetail() {
  const activeTableKey = ref(null); 
  const tableMeta = ref(null);
  const tableFields = ref([]);
  const isLoadingTable = ref(false);

  const selectTable = async (system, zone, tableName) => {
    activeTableKey.value = `${system}|${zone}|${tableName}`;
    isLoadingTable.value = true;
    try {
      const params = new URLSearchParams({ table_name: tableName, system: system, zone: zone });
      const res = await fetch('/api/tables?' + params.toString());
      if (!res.ok) throw new Error(`HTTP error!`);
      const data = await res.json();
      tableMeta.value = data.table || { system, data_zone: zone, table_view_name: tableName };
      tableFields.value = data.fields || [];
    } catch (error) {
      console.error("API Load Table Error:", error);
      tableMeta.value = { system, data_zone: zone, table_view_name: tableName };
      tableFields.value = [];
    } finally {
      isLoadingTable.value = false;
    }
  };

  const goHome = () => {
    activeTableKey.value = null;
    tableMeta.value = null;
  };

  return { activeTableKey, tableMeta, tableFields, isLoadingTable, selectTable, goHome };
}