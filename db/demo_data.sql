--
-- PostgreSQL database dump
--

\restrict wndXlLtRhf8ZErkdY0v3laussk2GU9WfkrxyiCXU4tthlprHC3UMLzfWiMIdmRe

-- Dumped from database version 18.4
-- Dumped by pg_dump version 18.4

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET transaction_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

--
-- Data for Name: categories; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.categories (id, name, description, is_active) VALUES ('67ee2ecf-6145-467e-a429-d22e64889db1', 'Giấy tờ', NULL, true);
INSERT INTO public.categories (id, name, description, is_active) VALUES ('297d1a83-492f-49a3-915b-e2908b38912d', 'Điện tử', NULL, true);
INSERT INTO public.categories (id, name, description, is_active) VALUES ('7b610ceb-c2ab-4693-8adc-370ed1d95b0f', 'Phụ kiện', NULL, true);
INSERT INTO public.categories (id, name, description, is_active) VALUES ('996bd90e-3043-46d9-936b-6b516fe636a9', 'Khác', NULL, true);
INSERT INTO public.categories (id, name, description, is_active) VALUES ('93a9be5e-96b7-4270-8332-fe87f80adf89', 'Ví', 'Ví tiền, ví đựng thẻ, bóp', true);
INSERT INTO public.categories (id, name, description, is_active) VALUES ('9f1fc63e-2cf3-4202-b504-ce648569be01', 'Sách vở', 'Giáo trình, vở ghi chép, tài liệu', true);
INSERT INTO public.categories (id, name, description, is_active) VALUES ('fd5beeeb-e1b4-489b-91ea-c8bef8084e78', 'Cổng A UIT', 'Cổng A UIT', true);
INSERT INTO public.categories (id, name, description, is_active) VALUES ('e86ae930-054c-495c-b4cd-1eb601be6f14', 'Cổng B UIT', 'Cổng B UIT', true);


--
-- Data for Name: locations; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.locations (id, name, description, is_active) VALUES ('1a1da4d0-e28a-4e47-afbd-5154b18b5010', 'Thư viện', NULL, true);
INSERT INTO public.locations (id, name, description, is_active) VALUES ('9bafeb83-a29f-440f-a191-00610ab8aebd', 'Giảng đường', NULL, true);
INSERT INTO public.locations (id, name, description, is_active) VALUES ('1e70ca3b-8f0b-4d02-b689-52474f8442f2', 'Căn tin', NULL, true);
INSERT INTO public.locations (id, name, description, is_active) VALUES ('b3c55707-d009-443d-bd21-37b968d2b9a5', 'Khu tự học', NULL, true);
INSERT INTO public.locations (id, name, description, is_active) VALUES ('fef70932-45b9-4f2e-bdac-6eb856777d51', 'Nhà xe', 'Khu giữ xe sinh viên', true);
INSERT INTO public.locations (id, name, description, is_active) VALUES ('3a3fc041-833e-4a19-992a-3754872d55c2', 'Toà B', 'Toà nhà B UIT', true);
INSERT INTO public.locations (id, name, description, is_active) VALUES ('a0680988-053e-4100-8bb1-e138246828f1', 'Toà A', 'Toà nhà A UIT', true);
INSERT INTO public.locations (id, name, description, is_active) VALUES ('7b408422-9fce-44a1-a5a5-75802b1af6ff', 'Toà C', 'Toà nhà C UIT', true);
INSERT INTO public.locations (id, name, description, is_active) VALUES ('eff66de4-0d52-4420-8ff7-d30b1f02dac7', 'Toà E', 'Toà nhà E UIT', true);


--
-- Data for Name: users; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.users (id, email, password_hash, full_name, role, contact_phone, is_active, created_at, updated_at) VALUES ('a2b70767-6807-4678-a7e8-acb0a9bba0ee', 'admin2@example.com', '$argon2id$v=19$m=65536,t=3,p=4$L2VlODzrfkPp/Oh9nZF90g$c5vqsKBRMAW6i0N2Wy9lipvbG+CuGPKKwa9FaXeahVM', 'Admin 2', 'ADMIN', NULL, true, '2026-12-02 16:57:31.485592+07', '2026-12-02 16:57:31.485592+07');
INSERT INTO public.users (id, email, password_hash, full_name, role, contact_phone, is_active, created_at, updated_at) VALUES ('956b407e-9489-4cf8-b3cc-79d18e39d279', 'user1@example.com', '$argon2id$v=19$m=65536,t=3,p=4$EodzsxImVGreMGVXsj7/pA$6eAorIBxAXjHiD40MfdDVb6EDpJtfiQEgbTST664Is4', 'User 1', 'USER', '0123456789', true, '2026-12-02 16:59:46.083225+07', '2026-12-02 16:59:46.083225+07');
INSERT INTO public.users (id, email, password_hash, full_name, role, contact_phone, is_active, created_at, updated_at) VALUES ('c5950e90-8feb-45d8-87fc-4c99b7002cb2', 'user2@example.com', '$argon2id$v=19$m=65536,t=3,p=4$53ljLNoh1CPQXUw8SG4EBg$mxPA1jzIXKjFvUPRWVXVyZeQ/DceCR78oJdibGWhhqg', 'User 2', 'USER', '0123456788', true, '2026-12-02 17:00:04.208551+07', '2026-12-02 17:00:04.208551+07');
INSERT INTO public.users (id, email, password_hash, full_name, role, contact_phone, is_active, created_at, updated_at) VALUES ('52e2bd9e-aa92-47a5-b776-1bc0602c4029', 'user3@example.com', '$argon2id$v=19$m=65536,t=3,p=4$L3nmHS8Z10fw0LmOLLa6ug$YC5PIKC3HAeuKBjy4V1NBlBK+x/u1fFMGvpcTvPdcOs', 'User 3', 'USER', '0123456787', true, '2026-12-02 17:00:13.631327+07', '2026-12-02 17:14:04.668766+07');
INSERT INTO public.users (id, email, password_hash, full_name, role, contact_phone, is_active, created_at, updated_at) VALUES ('ac739a10-ba2f-4f51-9cba-456619b16207', 'admin1@example.com', '$argon2id$v=19$m=65536,t=3,p=4$FCn2AuuS3/ivHawZazd/WA$Z3wy9qPNJ7cd0WdSx0kwTfn9KyV2PFgZALcjklcULKo', 'Admin 1', 'ADMIN', NULL, true, '2026-12-02 16:57:13.570039+07', '2026-12-02 17:40:51.719727+07');


--
-- Data for Name: found_reports; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.found_reports (id, user_id, category_id, location_id, item_name, color, found_at, description_public, private_identifiers, storage_note, status, created_at, updated_at, location_detail) VALUES ('9b80af0c-bef5-4b97-b049-6d4de13bd4a2', 'c5950e90-8feb-45d8-87fc-4c99b7002cb2', '297d1a83-492f-49a3-915b-e2908b38912d', 'fef70932-45b9-4f2e-bdac-6eb856777d51', 'Sạc dự phòng Xiaomi', 'đen', '2026-11-29 17:00:00+07', NULL, NULL, NULL, 'OPEN', '2026-12-03 10:22:15.976352+07', '2026-12-03 10:22:15.976352+07', NULL);
INSERT INTO public.found_reports (id, user_id, category_id, location_id, item_name, color, found_at, description_public, private_identifiers, storage_note, status, created_at, updated_at, location_detail) VALUES ('a3efa82e-5bd7-4cfe-b67b-152ec7d7f925', 'c5950e90-8feb-45d8-87fc-4c99b7002cb2', '996bd90e-3043-46d9-936b-6b516fe636a9', 'b3c55707-d009-443d-bd21-37b968d2b9a5', 'Áo khoác gió màu xám', 'xám', '2026-11-27 18:00:00+07', NULL, NULL, NULL, 'OPEN', '2026-12-03 10:22:32.532845+07', '2026-12-03 10:22:32.532845+07', NULL);
INSERT INTO public.found_reports (id, user_id, category_id, location_id, item_name, color, found_at, description_public, private_identifiers, storage_note, status, created_at, updated_at, location_detail) VALUES ('721f38ce-af22-455d-a445-fb1158742df0', 'c5950e90-8feb-45d8-87fc-4c99b7002cb2', '297d1a83-492f-49a3-915b-e2908b38912d', '1e70ca3b-8f0b-4d02-b689-52474f8442f2', 'Tai nghe Bluetooth', 'trắng', '2026-11-30 16:00:00+07', 'Chỉ còn hộp sạc và một bên tai', NULL, 'Đang giữ, liên hệ qua claim', 'OPEN', '2026-12-03 10:22:09.003246+07', '2026-12-03 11:32:28.558241+07', NULL);
INSERT INTO public.found_reports (id, user_id, category_id, location_id, item_name, color, found_at, description_public, private_identifiers, storage_note, status, created_at, updated_at, location_detail) VALUES ('621958c8-75cc-458f-9ddd-fb59fb70b121', 'c5950e90-8feb-45d8-87fc-4c99b7002cb2', '93a9be5e-96b7-4270-8332-fe87f80adf89', '1a1da4d0-e28a-4e47-afbd-5154b18b5010', 'Ví da màu đen', 'màu đen', '2026-12-01 10:30:00+07', 'Ví da gập đôi', 'Có thẻ sinh viên bên trong', 'Đã gửi quầy thủ thư tầng 1', 'RETURNED', '2026-12-03 10:22:01.336946+07', '2026-12-06 16:34:13.258891+07', 'Tầng 2, dưới gầm bàn');
INSERT INTO public.found_reports (id, user_id, category_id, location_id, item_name, color, found_at, description_public, private_identifiers, storage_note, status, created_at, updated_at, location_detail) VALUES ('654e4cb9-2889-4bf5-aa5e-3ab9a89a6c8e', 'c5950e90-8feb-45d8-87fc-4c99b7002cb2', '9f1fc63e-2cf3-4202-b504-ce648569be01', '9bafeb83-a29f-440f-a191-00610ab8aebd', 'Giáo trình Giải tích 1', NULL, '2026-11-28 10:00:00+07', 'Có ghi chú bút chì trong sách', NULL, NULL, 'RETURNED', '2026-12-03 10:22:23.277601+07', '2026-12-06 16:42:01.033604+07', NULL);


--
-- Data for Name: lost_reports; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.lost_reports (id, user_id, category_id, location_id, item_name, color, lost_at, description_public, private_identifiers, status, created_at, updated_at, location_detail) VALUES ('5522fdb2-c0db-448b-9858-bb429edfb4b9', '956b407e-9489-4cf8-b3cc-79d18e39d279', '297d1a83-492f-49a3-915b-e2908b38912d', '3a3fc041-833e-4a19-992a-3754872d55c2', 'Tai nghe Bluetooth AirPods', 'trắng', '2026-11-30 14:00:00+07', 'Hộp sạc có vết xước nhỏ', 'Khắc chữ GH ở mặt sau hộp sạc', 'OPEN', '2026-12-03 10:20:57.339138+07', '2026-12-03 10:20:57.339138+07', 'Phòng B1.12');
INSERT INTO public.lost_reports (id, user_id, category_id, location_id, item_name, color, lost_at, description_public, private_identifiers, status, created_at, updated_at, location_detail) VALUES ('227a79e4-3d60-446f-8a6e-cd5aeec3cdaf', '956b407e-9489-4cf8-b3cc-79d18e39d279', '67ee2ecf-6145-467e-a429-d22e64889db1', '9bafeb83-a29f-440f-a191-00610ab8aebd', 'Thẻ sinh viên', 'xanh dương', '2026-11-29 08:00:00+07', NULL, 'MSSV 22520001', 'OPEN', '2026-12-03 10:21:04.790707+07', '2026-12-03 10:21:04.790707+07', NULL);
INSERT INTO public.lost_reports (id, user_id, category_id, location_id, item_name, color, lost_at, description_public, private_identifiers, status, created_at, updated_at, location_detail) VALUES ('a4dd636b-ff3d-4a77-9868-99870edeca2d', '956b407e-9489-4cf8-b3cc-79d18e39d279', '996bd90e-3043-46d9-936b-6b516fe636a9', 'b3c55707-d009-443d-bd21-37b968d2b9a5', 'Bình nước giữ nhiệt', 'bạc', '2026-11-28 15:00:00+07', NULL, NULL, 'OPEN', '2026-12-03 10:21:13.913426+07', '2026-12-03 10:21:13.913426+07', NULL);
INSERT INTO public.lost_reports (id, user_id, category_id, location_id, item_name, color, lost_at, description_public, private_identifiers, status, created_at, updated_at, location_detail) VALUES ('edfc8af4-920a-447d-be88-0f4dcf294318', '956b407e-9489-4cf8-b3cc-79d18e39d279', '7b610ceb-c2ab-4693-8adc-370ed1d95b0f', '1e70ca3b-8f0b-4d02-b689-52474f8442f2', 'Ô dù gấp màu xanh lá', 'xanh lá', '2026-11-27 12:00:00+07', NULL, NULL, 'OPEN', '2026-12-03 10:21:20.801045+07', '2026-12-03 10:21:20.801045+07', NULL);
INSERT INTO public.lost_reports (id, user_id, category_id, location_id, item_name, color, lost_at, description_public, private_identifiers, status, created_at, updated_at, location_detail) VALUES ('a6dde065-1e79-4640-a63c-fab850d1ca7e', '956b407e-9489-4cf8-b3cc-79d18e39d279', '93a9be5e-96b7-4270-8332-fe87f80adf89', '1a1da4d0-e28a-4e47-afbd-5154b18b5010', 'Ví da đen', 'đen', '2026-12-01 09:00:00+07', 'Ví da nam, gập đôi, hơi sờn góc', 'Trong ví có thẻ sinh viên tên Nguyễn Văn A và 200.000đ', 'RESOLVED', '2026-12-03 10:19:03.299249+07', '2026-12-06 16:34:13.258891+07', 'Tầng 2, bàn gần cửa sổ');


--
-- Data for Name: claims; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.claims (id, found_report_id, lost_report_id, claimant_id, reviewed_by, status, reason, review_note, claimant_contact_consent, finder_contact_consent, contact_shared_at, created_at, updated_at, claimant_handover_confirmed_at, finder_handover_confirmed_at, handover_dispute_note, handover_disputed_by) VALUES ('472fe768-8e4e-4f5f-a517-bab4776b8418', '9b80af0c-bef5-4b97-b049-6d4de13bd4a2', NULL, '956b407e-9489-4cf8-b3cc-79d18e39d279', 'ac739a10-ba2f-4f51-9cba-456619b16207', 'REJECTED', 'Mình làm rơi sạc dự phòng màu đen gần đây.', 'Mô tả quá chung chung, không có đặc điểm nhận dạng riêng để xác minh.', false, false, NULL, '2026-12-06 12:48:19.574463+07', '2026-12-06 12:53:25.584084+07', NULL, NULL, NULL, NULL);
INSERT INTO public.claims (id, found_report_id, lost_report_id, claimant_id, reviewed_by, status, reason, review_note, claimant_contact_consent, finder_contact_consent, contact_shared_at, created_at, updated_at, claimant_handover_confirmed_at, finder_handover_confirmed_at, handover_dispute_note, handover_disputed_by) VALUES ('15e90ac6-eb2b-40fb-91f9-7bfdca9b90dc', 'a3efa82e-5bd7-4cfe-b67b-152ec7d7f925', NULL, '956b407e-9489-4cf8-b3cc-79d18e39d279', NULL, 'WITHDRAWN', 'Có thể là áo khoác của mình bỏ quên sau giờ học chiều 27/11.', NULL, false, false, NULL, '2026-12-06 12:48:30.114391+07', '2026-12-06 14:04:39.471153+07', NULL, NULL, NULL, NULL);
INSERT INTO public.claims (id, found_report_id, lost_report_id, claimant_id, reviewed_by, status, reason, review_note, claimant_contact_consent, finder_contact_consent, contact_shared_at, created_at, updated_at, claimant_handover_confirmed_at, finder_handover_confirmed_at, handover_dispute_note, handover_disputed_by) VALUES ('7d461464-be17-4442-893a-018d62d69d42', '621958c8-75cc-458f-9ddd-fb59fb70b121', 'a6dde065-1e79-4640-a63c-fab850d1ca7e', '956b407e-9489-4cf8-b3cc-79d18e39d279', 'ac739a10-ba2f-4f51-9cba-456619b16207', 'COMPLETED', 'Đây là ví của mình, bị mất ở Thư viện tầng 2 sáng 01/12 khoảng 9h.', 'Bằng chứng khớp với thông tin riêng của tin nhặt (thẻ sinh viên trong ví).', true, true, '2026-12-06 14:25:58.83545+07', '2026-12-06 12:43:27.502192+07', '2026-12-06 16:34:13.258891+07', '2026-12-06 16:32:17.096721+07', '2026-12-06 16:33:07.454701+07', NULL, NULL);
INSERT INTO public.claims (id, found_report_id, lost_report_id, claimant_id, reviewed_by, status, reason, review_note, claimant_contact_consent, finder_contact_consent, contact_shared_at, created_at, updated_at, claimant_handover_confirmed_at, finder_handover_confirmed_at, handover_dispute_note, handover_disputed_by) VALUES ('dbdfe8fe-d715-48c2-820c-97babb50ad29', '654e4cb9-2889-4bf5-aa5e-3ab9a89a6c8e', NULL, '52e2bd9e-aa92-47a5-b776-1bc0602c4029', 'ac739a10-ba2f-4f51-9cba-456619b16207', 'COMPLETED', 'Giáo trình Giải tích 1 của mình, bên trong có ghi chú bút chì chương 3.', 'Ghi chú bút chì trong sách khớp với mô tả.', true, true, '2026-12-06 16:40:15.716081+07', '2026-12-06 12:50:15.396483+07', '2026-12-06 16:42:01.033604+07', '2026-12-06 16:40:46.77565+07', '2026-12-06 16:41:32.574654+07', NULL, NULL);
INSERT INTO public.claims (id, found_report_id, lost_report_id, claimant_id, reviewed_by, status, reason, review_note, claimant_contact_consent, finder_contact_consent, contact_shared_at, created_at, updated_at, claimant_handover_confirmed_at, finder_handover_confirmed_at, handover_dispute_note, handover_disputed_by) VALUES ('23159cd8-1e4c-4e76-9046-2a491f373b82', '721f38ce-af22-455d-a445-fb1158742df0', '5522fdb2-c0db-448b-9858-bb429edfb4b9', '956b407e-9489-4cf8-b3cc-79d18e39d279', 'ac739a10-ba2f-4f51-9cba-456619b16207', 'CANCELLED', 'Tai nghe AirPods màu trắng của mình, mất ở phòng B1.12 chiều 30/11.', 'Bằng chứng khắc chữ GH khớp với mô tả, cho phép hai bên hẹn gặp.', true, true, '2026-12-07 20:32:29.212772+07', '2026-12-06 12:48:39.530412+07', '2026-12-07 20:35:31.406354+07', NULL, NULL, 'Gặp trực tiếp: hộp sạc không có chữ GH khắc ở mặt sau, không phải tai nghe của mình.', '956b407e-9489-4cf8-b3cc-79d18e39d279');


--
-- Data for Name: claim_evidence; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.claim_evidence (id, claim_id, evidence_text, file_reference, created_at) VALUES ('a316ce6d-398f-421c-8a50-2afc574d934d', '7d461464-be17-4442-893a-018d62d69d42', 'Trong ví có thẻ sinh viên tên User 1 và 200.000đ tiền mặt.', NULL, '2026-12-06 12:43:27.502192+07');
INSERT INTO public.claim_evidence (id, claim_id, evidence_text, file_reference, created_at) VALUES ('4fe021e7-4df7-48dc-af56-ed761675a0a4', '7d461464-be17-4442-893a-018d62d69d42', 'Ví da nam gập đôi, góc phải bị sờn. Có ảnh chụp ví từ trước.', 'https://toma.vn/datasite/San_Pham/San_Pham_Nam/Vi_Nam/VI2ANDG146/IMG_7408.jpg', '2026-12-06 12:45:55.514605+07');
INSERT INTO public.claim_evidence (id, claim_id, evidence_text, file_reference, created_at) VALUES ('af289630-687c-4a2c-849c-a25f2f9a84f4', '472fe768-8e4e-4f5f-a517-bab4776b8418', 'Sạc màu đen, dung lượng 10.000mAh.', NULL, '2026-12-06 12:48:19.574463+07');
INSERT INTO public.claim_evidence (id, claim_id, evidence_text, file_reference, created_at) VALUES ('161f39c9-ebfd-459a-99bf-b5ccdc389b76', '23159cd8-1e4c-4e76-9046-2a491f373b82', 'Mặt sau hộp sạc có khắc chữ GH và một vết xước nhỏ.', NULL, '2026-12-06 12:48:39.530412+07');
INSERT INTO public.claim_evidence (id, claim_id, evidence_text, file_reference, created_at) VALUES ('d3a5f976-ea4c-4847-ae9e-6d88e551cd8f', 'dbdfe8fe-d715-48c2-820c-97babb50ad29', 'Trang bìa trong có ghi tên lớp KHMT2022 bằng bút chì.', NULL, '2026-12-06 12:50:15.396483+07');


--
-- Data for Name: handover_records; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.handover_records (id, claim_id, verified_by, handed_over_at, method, confirmation_note, created_at) VALUES ('37658260-1f67-4eaf-a209-417c27ed3e13', '7d461464-be17-4442-893a-018d62d69d42', 'ac739a10-ba2f-4f51-9cba-456619b16207', '2026-12-06 16:34:13.258891+07', 'IN_PERSON', 'user1 và user2 tự hẹn gặp tại sảnh Thư viện qua số điện thoại đã chia sẻ, cùng xác nhận trong ứng dụng: thẻ sinh viên và 200.000đ trong ví khớp với mô tả.', '2026-12-06 16:34:13.258891+07');
INSERT INTO public.handover_records (id, claim_id, verified_by, handed_over_at, method, confirmation_note, created_at) VALUES ('da317d5f-11f5-4ec9-af15-c1a71cef1f53', 'dbdfe8fe-d715-48c2-820c-97babb50ad29', 'ac739a10-ba2f-4f51-9cba-456619b16207', '2026-12-06 16:42:01.033604+07', 'IN_PERSON', 'user3 và user2 đã gặp nhau tại sảnh tòa B và cùng xác nhận trong ứng dụng: ghi chú bút chì trong sách khớp với mô tả của người nhận.', '2026-12-06 16:42:01.033604+07');


--
-- Data for Name: matches; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.matches (id, lost_report_id, found_report_id, score, score_breakdown, algorithm_version, calculated_at, lost_notified_at, found_notified_at, lost_seen_at, found_seen_at) VALUES ('32927276-382c-4c4a-8085-2e414747cabc', 'a6dde065-1e79-4640-a63c-fab850d1ca7e', '621958c8-75cc-458f-9ddd-fb59fb70b121', 92.94, '{"name": {"score": 92.5, "reason": "Tên tài sản tương đồng rất cao (92.5%)", "weight": 0.35, "details": {"token_set_ratio": 100.0, "token_sort_ratio": 81.82, "levenshtein_ratio": 81.82}, "weighted_score": 32.38}, "time": {"score": 99.55, "reason": "Thời gian xảy ra cách nhau 0.1 ngày (99.55% khớp)", "weight": 0.1, "details": {"diff_days": 0.0625, "diff_seconds": 5400.0}, "weighted_score": 9.96}, "color": {"score": 70.71, "reason": "Màu sắc tương đồng (70.71%)", "weight": 0.15, "details": {"fuzzy_score": 70.71}, "weighted_score": 10.61}, "category": {"score": 100.0, "reason": "Cùng danh mục (93a9be5e-96b7-4270-8332-fe87f80adf89)", "weight": 0.25, "details": {"matched": true}, "weighted_score": 25.0}, "location": {"score": 100.0, "reason": "Cùng địa điểm (1a1da4d0-e28a-4e47-afbd-5154b18b5010)", "weight": 0.15, "details": {"matched": true}, "weighted_score": 15.0}}', 'rules-v1', '2026-12-03 10:22:01.336946+07', '2026-12-03 10:22:01.367003+07', '2026-12-03 10:22:01.367003+07', NULL, NULL);
INSERT INTO public.matches (id, lost_report_id, found_report_id, score, score_breakdown, algorithm_version, calculated_at, lost_notified_at, found_notified_at, lost_seen_at, found_seen_at) VALUES ('06980ab4-180c-4a8c-ad41-db9e0429e443', '5522fdb2-c0db-448b-9858-bb429edfb4b9', '721f38ce-af22-455d-a445-fb1158742df0', 80.74, '{"name": {"score": 88.0, "reason": "Tên tài sản tương đồng rất cao (88.0%)", "weight": 0.35, "details": {"token_set_ratio": 100.0, "token_sort_ratio": 80.0, "levenshtein_ratio": 80.0}, "weighted_score": 30.8}, "time": {"score": 99.4, "reason": "Thời gian xảy ra cách nhau 0.1 ngày (99.4% khớp)", "weight": 0.1, "details": {"diff_days": 0.08333333333333333, "diff_seconds": 7200.0}, "weighted_score": 9.94}, "color": {"score": 100.0, "reason": "Màu sắc trùng khớp hoàn toàn (''trắng'' / ''trắng'')", "weight": 0.15, "details": {"fuzzy_score": 100.0}, "weighted_score": 15.0}, "category": {"score": 100.0, "reason": "Cùng danh mục (297d1a83-492f-49a3-915b-e2908b38912d)", "weight": 0.25, "details": {"matched": true}, "weighted_score": 25.0}, "location": {"score": 0.0, "reason": "Khác địa điểm thất lạc và nhặt được", "weight": 0.15, "details": {"matched": false}, "weighted_score": 0.0}}', 'rules-v1', '2026-12-03 11:32:28.558241+07', '2026-12-03 11:32:28.628864+07', '2026-12-03 11:32:28.628864+07', NULL, NULL);


--
-- PostgreSQL database dump complete
--

\unrestrict wndXlLtRhf8ZErkdY0v3laussk2GU9WfkrxyiCXU4tthlprHC3UMLzfWiMIdmRe

