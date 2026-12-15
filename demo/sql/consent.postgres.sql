--
-- PostgreSQL database dump
--

-- Dumped from database version 17.12
-- Dumped by pg_dump version 17.12

--
-- Name: dpdp_append_only(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.dpdp_append_only() RETURNS trigger
    LANGUAGE plpgsql
    AS $$ BEGIN RAISE EXCEPTION 'append-only table'; END $$;

--
-- Name: consent_events; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.consent_events (
    id integer NOT NULL,
    person character varying(64) NOT NULL,
    purpose character varying(64) NOT NULL,
    action character varying(16) NOT NULL,
    guardian character varying(64),
    guardian_proof character varying(200),
    notice_hash character varying(64),
    channel character varying(32) NOT NULL,
    at timestamp without time zone NOT NULL,
    actor character varying(64)
);

--
-- Name: consent_events_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.consent_events_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

--
-- Name: consent_events_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.consent_events_id_seq OWNED BY public.consent_events.id;

--
-- Name: decisions; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.decisions (
    id integer NOT NULL,
    table_name character varying(128) NOT NULL,
    person character varying(64) NOT NULL,
    outcome character varying(16) NOT NULL,
    reason character varying(64) NOT NULL,
    at timestamp without time zone NOT NULL
);

--
-- Name: decisions_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.decisions_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

--
-- Name: decisions_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.decisions_id_seq OWNED BY public.decisions.id;

--
-- Name: notices; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.notices (
    id integer NOT NULL,
    purpose character varying(64) NOT NULL,
    hash character varying(64) NOT NULL,
    body text NOT NULL
);

--
-- Name: notices_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.notices_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

--
-- Name: notices_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.notices_id_seq OWNED BY public.notices.id;

--
-- Name: schema_snapshot; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.schema_snapshot (
    table_name character varying(128) NOT NULL,
    column_name character varying(128) NOT NULL
);

--
-- Name: staff; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.staff (
    username character varying(64) NOT NULL,
    password_hash character varying(200) NOT NULL,
    active integer NOT NULL,
    created_at timestamp without time zone NOT NULL
);

--
-- Name: consent_events id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.consent_events ALTER COLUMN id SET DEFAULT nextval('public.consent_events_id_seq'::regclass);

--
-- Name: decisions id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.decisions ALTER COLUMN id SET DEFAULT nextval('public.decisions_id_seq'::regclass);

--
-- Name: notices id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.notices ALTER COLUMN id SET DEFAULT nextval('public.notices_id_seq'::regclass);

--
-- Name: consent_events consent_events_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.consent_events
    ADD CONSTRAINT consent_events_pkey PRIMARY KEY (id);

--
-- Name: decisions decisions_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.decisions
    ADD CONSTRAINT decisions_pkey PRIMARY KEY (id);

--
-- Name: notices notices_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.notices
    ADD CONSTRAINT notices_pkey PRIMARY KEY (id);

--
-- Name: notices notices_purpose_hash_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.notices
    ADD CONSTRAINT notices_purpose_hash_key UNIQUE (purpose, hash);

--
-- Name: schema_snapshot schema_snapshot_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.schema_snapshot
    ADD CONSTRAINT schema_snapshot_pkey PRIMARY KEY (table_name, column_name);

--
-- Name: staff staff_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.staff
    ADD CONSTRAINT staff_pkey PRIMARY KEY (username);

--
-- Name: ix_consent_events_person; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_consent_events_person ON public.consent_events USING btree (person);

--
-- Name: consent_events consent_events_append_only; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER consent_events_append_only BEFORE DELETE OR UPDATE OR TRUNCATE ON public.consent_events FOR EACH STATEMENT EXECUTE FUNCTION public.dpdp_append_only();

--
-- Name: decisions decisions_append_only; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER decisions_append_only BEFORE DELETE OR UPDATE OR TRUNCATE ON public.decisions FOR EACH STATEMENT EXECUTE FUNCTION public.dpdp_append_only();

--
-- Name: notices notices_append_only; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER notices_append_only BEFORE DELETE OR UPDATE OR TRUNCATE ON public.notices FOR EACH STATEMENT EXECUTE FUNCTION public.dpdp_append_only();

--
-- PostgreSQL database dump complete
--

