# TextRPG_AI（開発中）

> 第1弾 [AI_RPG](https://github.com/max312444/AI_RPG) の設計上の問題点を踏まえ、状態管理まわりを再設計して開発しているプロジェクトです。
> 現在も継続的に改善中で、本 README は現時点までの内容を整理したものです。

## 開発開始日

2026年6月26日〜（継続中）

## 概要

Claude をゲームマスターとして活用したフルスタック型テキストアドベンチャーゲームです。
第1弾から Tool Use ベースのゲーム状態管理という基本設計は引き継ぎつつ、職業（ジョブ）システム、スキルシステム、NPC関係、クエストなど、ゲームとしての要素を拡張しています。

## 技術スタック

**バックエンド**
- Python / FastAPI
- PostgreSQL + pgvector（セマンティックメモリ用）
- Anthropic API + Groq（LLM）
- sentence-transformers（多言語対応埋め込みモデル）

**フロントエンド**
- Vue 3 + Vite
- Pinia（状態管理）
- Vue Router

**インフラ**
- Docker Compose

## アーキテクチャ

**Tool 一覧（19個）**

状態照会・戦闘・移動などの基本機能に加え、以下を追加：

- `npc_interact` / `update_npc_relation` — NPCとの会話・関係値管理
- `search_memory` / `save_memory` — pgvector を用いたセマンティック記憶の保存・検索
- `promote_job` / `event_job_transfer` — 職業の昇格・転職
- `create_quest` / `update_quest` — クエスト生成・進行管理
- `get_skills` / `use_skill` / `upgrade_skill` — スキルシステム
- `adjust_difficulty` — 難易度の動的調整

**世界観分岐**
`story_configs` テーブルにより、ファンタジー（fantasy）／武侠（martial_arts）など複数の世界観を切り替え可能。武侠世界観では正派・邪派・魔教といった門派体系で職業を再構成。

**データベース設計**
`players`, `job_definitions`, `npc_definitions`, `npc_relationships`, `locations`, `monsters`, `item_definitions`, `battles`, `battle_logs`, `quests`, `skill_definitions`, `player_skills`, `memories` など、第1弾より細分化されたテーブル構成。

## 現在の開発状況

基本的な戦闘・ストーリー生成・スキルシステム・世界観別職業分岐までは実装済み。ただし、戦闘開始時や再戦闘時に処理が正しく行われないバグが残っており、現在修正中です。

## 今後の予定

戦闘まわりのバグ修正を優先し、その後ピクセルアート素材の拡充（現在6種のみ）とNPC関係システムの調整を進める予定です。
