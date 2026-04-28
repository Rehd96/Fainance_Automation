import { createRouter, createWebHistory } from "vue-router";
import Upload       from "../views/Upload.vue";
import Dashboard    from "../views/Dashboard.vue";
import Operator     from "../views/Operator.vue";
import Transactions from "../views/Transactions.vue";
import Logs         from "../views/Logs.vue";

export default createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    { path: "/",             component: Upload       },
    { path: "/dashboard",    component: Dashboard    },
    { path: "/operator",     component: Operator     },
    { path: "/transactions", component: Transactions },
    { path: "/logs",         component: Logs         },
  ],
});
