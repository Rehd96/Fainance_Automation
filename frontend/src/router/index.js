import { createRouter, createWebHistory } from "vue-router";
import Dashboard from "../views/Dashboard.vue";
import Operator  from "../views/Operator.vue";

export default createRouter({
  history: createWebHistory(),
  routes: [
    { path: "/",          redirect: "/dashboard" },
    { path: "/dashboard", component: Dashboard },
    { path: "/operator",  component: Operator  },
  ],
});
