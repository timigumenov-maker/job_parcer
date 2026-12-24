export default {
  async fetch(request, env) {
    const url = new URL(request.url);

    if (request.method === "POST" && url.pathname === "/telegram") {
      let update;
      try {
        update = await request.json();
      } catch {
        return new Response("Invalid JSON", { status: 400 });
      }

      const message = update.message;
      const callback = update.callback_query;
      const chatId =
        String(callback?.message?.chat?.id || message?.chat?.id || "");

      if (chatId !== env.ALLOWED_CHAT_ID) {
        return new Response("Forbidden", { status: 403 });
      }

      if (callback?.data === "run_job_search") {
        await answerCallback(env, callback.id, "Запускаю поиск...");
        await dispatchWorkflow(env);
        await sendTelegram(
          env,
          chatId,
          "Поиск вакансий запущен. Результат появится через несколько минут."
        );
        return new Response("ok");
      }

      if (message?.text === "/start") {
        await sendTelegram(
          env,
          chatId,
          "Запуск поиска fresh-вакансий",
          {
            inline_keyboard: [
              [{ text: "Найти вакансии сейчас", callback_data: "run_job_search" }],
            ],
          }
        );
        return new Response("ok");
      }

      return new Response("ok");
    }

    return new Response("Job search webhook");
  },
};

async function answerCallback(env, callbackId, text) {
  await fetch(
    `https://api.telegram.org/bot${env.TELEGRAM_BOT_TOKEN}/answerCallbackQuery`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ callback_query_id: callbackId, text }),
    }
  );
}

async function sendTelegram(env, chatId, text, replyMarkup) {
  const body = {
    chat_id: chatId,
    text,
  };
  if (replyMarkup) body.reply_markup = replyMarkup;

  await fetch(
    `https://api.telegram.org/bot${env.TELEGRAM_BOT_TOKEN}/sendMessage`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }
  );
}

async function dispatchWorkflow(env) {
  const response = await fetch(
    `https://api.github.com/repos/${env.GITHUB_REPOSITORY}/dispatches`,
    {
      method: "POST",
      headers: {
        Accept: "application/vnd.github+json",
        Authorization: `Bearer ${env.GITHUB_PAT}`,
        "X-Github-Api-Version": "2022-11-28",
        "User-Agent": "telegram-job-search",
      },
      body: JSON.stringify({
        event_type: "run-job-search",
        client_payload: { source: "telegram" },
      }),
    }
  );

  if (!response.ok) {
    throw new Error(`GitHub dispatch failed: ${response.status}`);
  }
}
