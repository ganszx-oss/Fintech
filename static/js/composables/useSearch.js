import { ref, computed, watch, nextTick } from 'vue';

export function useSearch(treeData, expandedNodes, selectTable) {
  const searchQuery = ref('');
  const showDropdown = ref(false);
  const focusedIndex = ref(-1);
  const apiFieldResults = ref([]);
  const isLoadingFields = ref(false);
  const highlightedField = ref(null);

  const normalizeString = (str) => str ? str.toUpperCase().replace(/[^A-Z0-9]/g, '').trim() : '';
  const normalizeZone = (zoneName) => zoneName ? zoneName.toUpperCase().replace(/\s*ZONE$/i, '').trim() : '';

  const buildFuzzyRegex = (query) => {
    const cleanQuery = query.replace(/[^a-zA-Z0-9_\-\s]/g, '');
    if (!cleanQuery) return null;
    const regexStr = cleanQuery.split('').map(char => char.replace(/[-\/\\^$*+?.()|[\]{}]/g, '\\$&')).join('.*?');
    return new RegExp(regexStr, 'i');
  };

  const suggestions = computed(() => {
    const rawQuery = searchQuery.value.trim();
    if (!rawQuery) return [];
    const regex = buildFuzzyRegex(rawQuery);
    const normQuery = normalizeString(rawQuery);
    if (!regex) return [];

    const groups = {}; 
    for (const sys in treeData.value) {
      for (const zone in treeData.value[sys]) {
        treeData.value[sys][zone].forEach(table => {
          if (regex.test(table) || normalizeString(table).includes(normQuery)) {
            const key = `${sys}|${zone}|${table}`;
            groups[key] = { key, system: sys, zone, tableName: table, tableMatches: true, matchedFields: [] };
          }
        });
      }
    }
    
    apiFieldResults.value.forEach(f => {
      let matchedZone = f.data_zone || 'Silver';
      const key = `${f.system}|${matchedZone}|${f.table_view_name}`;
      if (!groups[key]) groups[key] = { key, system: f.system, zone: matchedZone, tableName: f.table_view_name, tableMatches: false, matchedFields: [] };
      if (!groups[key].matchedFields.some(item => item.fieldName === f.table_view_field_name)) {
        groups[key].matchedFields.push({ fieldName: f.table_view_field_name, desc: f.table_view_field_short_description });
      }
    });
    return Object.values(groups);
  });

  let debounceTimeout = null;
  const searchFieldsViaApi = async () => {
    const queryVal = searchQuery.value.trim();
    if (!queryVal) { apiFieldResults.value = []; isLoadingFields.value = false; return; }
    isLoadingFields.value = true;
    try {
      const res = await fetch(`/api/fields?q=${encodeURIComponent(queryVal)}`);
      const data = await res.json();
      apiFieldResults.value = data.fields || [];
    } catch (error) { apiFieldResults.value = []; } 
    finally { isLoadingFields.value = false; }
  };

  watch(searchQuery, () => {
    focusedIndex.value = -1; showDropdown.value = true;
    clearTimeout(debounceTimeout);
    debounceTimeout = setTimeout(searchFieldsViaApi, 300); 
  });

  const clearSearch = () => { searchQuery.value = ''; apiFieldResults.value = []; focusedIndex.value = -1; };
  const closeSearchDropdown = () => { showDropdown.value = false; focusedIndex.value = -1; };

  const navigateSuggestions = (dir) => {
    if (suggestions.value.length === 0) return;
    showDropdown.value = true;
    focusedIndex.value = (focusedIndex.value + dir + suggestions.value.length) % suggestions.value.length;
  };

  const confirmSuggestion = () => {
    if (focusedIndex.value >= 0 && focusedIndex.value < suggestions.value.length) {
      selectAndLocate(suggestions.value[focusedIndex.value]);
    }
  };

  const selectAndLocate = async (item) => {
    closeSearchDropdown();
    // 💡 依賴調用：直接改變外部傳入的狀態
    expandedNodes[item.system] = true;
    expandedNodes[`${item.system}-${item.zone}`] = true;
    await selectTable(item.system, item.zone, item.tableName);
    
    if (item.matchedFields && item.matchedFields.length > 0) {
      const firstMatchedField = item.matchedFields[0].fieldName;
      highlightedField.value = firstMatchedField;
      nextTick(() => {
        setTimeout(() => {
          const targetRow = document.getElementById('field-row-' + firstMatchedField);
          if (targetRow) {
            targetRow.scrollIntoView({ behavior: 'smooth', block: 'center' });
            setTimeout(() => { if (highlightedField.value === firstMatchedField) highlightedField.value = null; }, 3500); 
          }
        }, 100);
      });
    }
  };

  return { searchQuery, showDropdown, focusedIndex, suggestions, isLoadingFields, highlightedField, clearSearch, closeSearchDropdown, navigateSuggestions, confirmSuggestion, selectAndLocate };
}