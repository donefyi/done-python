// Provide the storage interface used by the prototype on a regular web origin.
const doneStorageUser = document.getElementById('done-logout').dataset.userId;

window.storage = {
  async get(key, shared) {
    const value = localStorage.getItem(this.storageKey(key, shared));
    return value === null ? null : { key, value, shared };
  },

  async set(key, value, shared) {
    localStorage.setItem(this.storageKey(key, shared), value);
    return { key, value, shared };
  },

  storageKey(key, shared) {
    return `done-v1.133:${doneStorageUser}:${shared ? 'shared' : 'personal'}:${key}`;
  },
};
