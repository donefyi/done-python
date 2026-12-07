// Provide the storage interface used by the prototype on a regular web origin.
const doneStorageContext = document.getElementById('done-logout')?.dataset ?? {};

window.storage = {
  async get(key, shared) {
    if (!doneStorageContext.locationKey) return null;
    const value = localStorage.getItem(this.storageKey(key, shared));
    return value === null ? null : { key, value, shared };
  },

  async set(key, value, shared) {
    if (doneStorageContext.locationKey) {
      localStorage.setItem(this.storageKey(key, shared), value);
    }
    return { key, value, shared };
  },

  storageKey(key, shared) {
    return `done-v1.133:${doneStorageContext.userId}:${doneStorageContext.locationKey}:${shared ? 'shared' : 'personal'}:${key}`;
  },
};
