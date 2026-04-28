"use strict";
const { Kafka } = require("kafkajs");
const { saveInvoice, incrementStats, getStats } = require("./redis");
const logger = require("./logger");

const kafka = new Kafka({
  clientId: "fainance-backend",
  brokers:  [(process.env.KAFKA_BOOTSTRAP_SERVERS || "kafka:9092")],
  retry: { retries: 10, initialRetryTime: 1000 },
});

// ── Start consumer and wire to Socket.io ──────────────────────────────────────

async function startConsumer(io) {
  const consumer = kafka.consumer({ groupId: "backend-group" });

  await consumer.connect();
  // Subscribe to the final decisions topic (used by Dashboard)
  // and to validated (used by Operator pipeline view)
  await consumer.subscribe({ topics: ["invoices.decisions", "invoices.validated"], fromBeginning: false });

  logger.info("consumer", "subscribed", "invoices.decisions + invoices.validated");

  await consumer.run({
    eachMessage: async ({ topic, message }) => {
      let envelope;
      try {
        envelope = JSON.parse(message.value.toString());
      } catch {
        return;
      }

      if (topic === "invoices.decisions") {
        // Persist and emit to all clients
        await saveInvoice(envelope);
        await incrementStats(envelope.decision);

        const stats = await getStats();
        io.emit("invoice:new",    envelope);
        io.emit("stats:update",   stats);

        const status = envelope.decision?.status || "unknown";
        logger.info("pipeline", `decision.${status}`,
          `${envelope.invoice_id} → ${status.toUpperCase()}`,
          {
            invoice_id:        envelope.invoice_id,
            status,
            escalation_reason: envelope.decision?.escalation_reason,
            amount:            envelope.payload?.amount,
            currency:          envelope.payload?.currency,
            supplier:          envelope.payload?.supplier_name,
            actor_type:        envelope.actor_type,
            processing_time_ms: envelope.processing_time_ms,
          });
      }

      if (topic === "invoices.validated") {
        io.emit("invoice:stage", {
          invoice_id: envelope.invoice_id,
          stage:      envelope.stage,
          validation: envelope.validation,
          processed_at: envelope.processed_at,
        });
        logger.debug("pipeline", "stage.validated", envelope.invoice_id, {
          invoice_id: envelope.invoice_id,
          is_valid:   envelope.validation?.is_valid,
          errors:     envelope.validation?.errors,
        });
      }
    },
  });
}

module.exports = { startConsumer };
