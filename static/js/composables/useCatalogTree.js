import { ref, reactive } from 'vue';

export function useCatalogTree() {
  const isSidebarOpen = ref(true);
  const treeData = ref({});
  const expandedNodes = reactive({});
  const isLoadingTree = ref(false);


  const adaptAndFlattenTree = (originalTree) => {
    const cleanedTree = {};
    for (const system in originalTree) {
      cleanedTree[system] = {};
      for (const zone in originalTree[system]) {
        const zoneKey = zone.toUpperCase().replace(/\s*ZONE$/i, '').trim();
        const nodeValue = originalTree[system][zone];
        let list = Array.isArray(nodeValue) ? nodeValue : [];
        const uniqueTables = [...new Set(list)].map(t => String(t).trim()).filter(t => t && t.toLowerCase() !== 'nan');
        if (!cleanedTree[system][zoneKey]) cleanedTree[system][zoneKey] = [];
        cleanedTree[system][zoneKey] = [...new Set([...cleanedTree[system][zoneKey], ...uniqueTables])].sort();
      }
      for (const zoneKey in cleanedTree[system]) {
        if (cleanedTree[system][zoneKey].length === 0) delete cleanedTree[system][zoneKey];
      }
    }
    return cleanedTree;
  };

  const loadTree = async () => {
    isLoadingTree.value = true;
    try {
      const res = await fetch('/api/tree');
      const data = await res.json();
      treeData.value = adaptAndFlattenTree(data.tree || data);
      Object.keys(treeData.value).forEach(sys => {
        expandedNodes[sys] = true;
        Object.keys(treeData.value[sys]).forEach(zone => { expandedNodes[sys+'-'+zone] = true; });
      });
    } catch (error) {
      console.error("API Load Tree Error:", error);
    } finally {
      isLoadingTree.value = false;
    }
  };

  const toggleNode = (id) => { expandedNodes[id] = !expandedNodes[id]; };

  return { isSidebarOpen, treeData, expandedNodes, isLoadingTree, loadTree, toggleNode };
}