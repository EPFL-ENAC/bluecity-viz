import { defineStore } from 'pinia'
import { computed, ref } from 'vue'

export const useApiKeyStore = defineStore('apiKey', () => {
  // In localStorage on purpose: the user types the key once, not at every
  // visit. Any script on the page can read it, but the same script could read
  // it from the requests too.
  const API_KEY_STORAGE_KEY = 'bluecity-api-key'
  const apiKey = ref<string | null>(localStorage.getItem(API_KEY_STORAGE_KEY))

  const hasApiKey = computed(() => !!apiKey.value)

  function setApiKey(key: string) {
    apiKey.value = key
    localStorage.setItem(API_KEY_STORAGE_KEY, key)
  }

  function clearApiKey() {
    apiKey.value = null
    localStorage.removeItem(API_KEY_STORAGE_KEY)
  }

  return {
    apiKey,
    hasApiKey,
    setApiKey,
    clearApiKey
  }
})
