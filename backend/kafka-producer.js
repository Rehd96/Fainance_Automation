"use strict";
const { Kafka } = require("kafkajs");

const kafka    = new Kafka({ brokers: [(process.env.KAFKA_BOOTSTRAP_SERVERS || "kafka:9092")] });
const producer = kafka.producer();
let connected  = false;

async function getProducer() {
  if (!connected) {
    await producer.connect();
    connected = true;
  }
  return producer;
}

module.exports = { getProducer };
